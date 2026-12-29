"""Preview directory notifications. Only the serialized main workflow can publish."""

import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

if __package__:
    from . import directory, discovery_drafts as drafts, github_discovery as gh
else:
    import directory
    import discovery_drafts as drafts
    import github_discovery as gh

OWNER = "simonjacknine"
API = f"repos/{drafts.REPOSITORY}"
OUTPUT = directory.SOURCE.parents[1] / "dist/directory-review"
MARKER = re.compile(r"<!-- addon-gazette-discovery:v1 ([a-z0-9._!:/ -]+) -->")
TRUSTED = {OWNER, "github-actions[bot]"}
LIMIT = 10


def pages(path):
    # List endpoints include closed issues and avoid the search index's update delay.
    for page in range(1, 101):
        batch = gh.github(f"{API}/{path}&sort=created&direction=asc&per_page=100&page={page}")
        if not isinstance(batch, list) or len(batch) > 100:
            raise ValueError("Invalid issue history")
        yield from batch
        if len(batch) < 100:
            return
    raise ValueError("Incomplete issue history")


def manual_keys(title, body):
    """Match submission forms and tracking lists, excluding unrelated outreach."""
    if not (re.match(r"^\[(directory|discovery)\]", title, re.I)
            or "### CurseForge project" in body and "### Release with Gazette support" in body
            or re.search(r"\badd .* to the directory\b", title, re.I)):
        return set()
    body = body.lower()
    result = set()
    for prefix, pattern in (
        ("slug", r"https?://(?:www\.)?curseforge\.com/wow/addons/([a-z0-9-]+)"),
        ("cf", r"https?://(?:www\.)?curseforge\.com/projects/([0-9]+)"),
        ("cf", r"\bcurseforge (?:project )?(?:id\s*)?[:# ]+([0-9]+)"),
        ("repo", rf"https?://github\.com/({directory.REPO})(?:/releases(?=[/)\s?#]|$)|/?(?=[)\s?#]|$))"),
        ("folder", r"/gazette check ([!a-z0-9_-]+)"),
    ):
        result.update(f"{prefix}:{value}" for value in re.findall(pattern, body))
    name = re.sub(r"^\[(directory|discovery)\]\s*(?:new addon gazette integration detected\s*[-–—]\s*)?",
                  "", title, flags=re.I)
    result.add("name:" + name.strip().casefold())
    return result


@dataclass
class Ticket:
    number: int
    closed: bool
    assigned: bool
    manual: set
    notified: set = field(default_factory=set)

    def read_marker(self, message):
        if (message.get("user") or {}).get("login", "").lower() in TRUSTED:
            for marker in MARKER.findall(message["body"] or ""):
                self.notified.update(marker.split())


def history():
    tickets = {}
    for item in pages("issues?state=all"):
        if "pull_request" in item:
            continue
        number = item["number"]
        if type(number) is not int or number <= 0 or item["state"] not in {"open", "closed"}:
            raise ValueError("Invalid issue metadata")
        ticket = Ticket(number, item["state"] == "closed", assigned(item),
                        manual_keys(item["title"], item["body"] or ""))
        ticket.read_marker(item)
        if ticket.notified:
            # A generated issue can link to a repository with more than one addon.
            # Only the addon's own identifiers apply to this single-project issue.
            ticket.manual.clear()
        tickets[number] = ticket
    for comment in pages("issues/comments?since=1970-01-01T00:00:00Z"):
        number = int(comment["issue_url"].rsplit("/", 1)[1])
        if number in tickets:
            tickets[number].read_marker(comment)
    return list(tickets.values())


def assigned(issue):
    return any(user["login"].lower() == OWNER for user in issue["assignees"])


def plan(candidate, tickets):
    """Return one action. A closed or already notified match wins over a fresh draft."""
    aliases = candidate.identities | {"repo:" + repo for repo in candidate.repositories}
    names = {"name:" + candidate.entry[k].casefold() for k in ("name", "folder") if candidate.entry[k]}
    existing = None
    for ticket in tickets:
        if candidate.identities & ticket.notified:
            if ticket.closed or ticket.assigned:
                return "skip", ticket
            return "assign", ticket
        if (aliases | names) & ticket.manual:
            if ticket.closed:
                return "skip", ticket
            existing = existing or ticket
    return ("comment", existing) if existing else ("create", None)


def message(candidate, comment=False):
    # Never key notifications on tag, date, archive, client or workflow run.
    marker = "<!-- addon-gazette-discovery:v1 " + " ".join(sorted(candidate.identities)) + " -->"
    intro = f"@{OWNER} A watched addon now ships a provider.\n\n" if comment else ""
    return f"{marker}\n{intro}{candidate.body}"


def post(path, payload):
    """Never retry an uncertain write. The next run reconciles markers first."""
    try:
        result = subprocess.run(
            ["gh", "api", "--method", "POST", f"{API}/{path}", "--input", "-"],
            input=json.dumps(payload).encode(), capture_output=True, timeout=30, check=True,
        )
        response = json.loads(result.stdout)
        if isinstance(response, dict):
            return response
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    raise gh.GitHubError("Unconfirmed issue update. Check GitHub before rerunning.") from None


def publish(action, ticket, candidate):
    if action == "create":
        posted = post("issues", {"title": candidate.title, "body": message(candidate), "assignees": [OWNER]})
        ticket = Ticket(posted["number"], False, assigned(posted), set())
    if not ticket.assigned:
        response = post(f"issues/{ticket.number}/assignees", {"assignees": [OWNER]})
        if not assigned(response):
            raise gh.GitHubError("Could not assign the discovery issue.")
        ticket.assigned = True
    if action == "comment":
        post(f"issues/{ticket.number}/comments", {"body": message(candidate, comment=True)})
    return ticket.number


def guard():
    expected = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": drafts.REPOSITORY,
                "GITHUB_REPOSITORY_ID": "1477102888", "GITHUB_REF": "refs/heads/main"}
    if (not all(os.getenv(k) == v for k, v in expected.items())
            or os.getenv("GITHUB_EVENT_NAME") not in {"push", "schedule"}):
        raise ValueError("Publishing requires the main discovery workflow")
    if gh.github(f"{API}/commits/main")["sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError("Stale discovery run. Wait for the next current main scan.")


def run(write=False):
    if write:
        guard()
    path = OUTPUT / "candidates.json"
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Candidate artifact exceeds size limit")
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or len(records) > 5000:
        raise ValueError("Invalid candidate list")
    projects = directory.load()
    # Resolve optional metadata only in the read-only preview job. Revalidate it in the writer.
    warnings = []
    groups = drafts.group(records, projects, enrich=not write, warnings=warnings)
    if not write:
        path.write_text(json.dumps(records) + "\n", encoding="utf-8")
    watch = json.loads(gh.WATCH.read_text(encoding="utf-8"))
    candidates = [drafts.draft(group, watch) for group in groups]
    tickets = history() if candidates else []
    actions = [(*plan(candidate, tickets), candidate) for candidate in candidates]
    pending = sum(action != "skip" for action, _, _ in actions)
    lines = ["## Directory notifications" + ("" if write else " · preview"), "",
             f"{len(candidates)} unlisted addons · {len(actions) - pending} already handled", *warnings]
    previews, sent = [], 0
    for action, ticket, candidate in actions:
        number = ticket.number if ticket else None
        if action != "skip" and sent >= LIMIT:
            action = "deferred (notification limit)"
        elif write and action != "skip":
            number = publish(action, ticket, candidate)
            sent += 1
            action = {"create": "created", "comment": "commented on", "assign": "assigned"}[action]
        link = f" [#{number}]({drafts.HOME}/issues/{number})" if number else ""
        folder = candidate.entry["folder"] or "multiple folders"
        lines.append(f"- `{folder}` · {action}{link}")
        if not write and action in {"create", "comment"}:
            previews.extend(["", f"## {candidate.title}{link}", "", message(candidate, action == "comment")])
    lines.insert(3, f"{sent} sent · {pending - sent} deferred" if write else f"{pending} pending")
    summary = "\n".join(lines) + "\n"
    if not write:
        (OUTPUT / "issue-previews.md").write_text(summary + "\n".join(previews), encoding="utf-8")
        if output := os.getenv("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8") as file:
                file.write(f"has_candidates={str(pending > 0).lower()}\n")
    if step := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(step).open("a", encoding="utf-8") as file:
            file.write(summary)
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Write issues in the trusted main workflow")
    try:
        run(parser.parse_args().publish)
    except (ValueError, KeyError, TypeError, OSError, gh.GitHubError) as error:
        raise SystemExit(f"Directory notification failed: {error}") from None
