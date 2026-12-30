"""Preview directory notifications. Only the serialized main workflow can publish."""

import argparse
import hashlib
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
MARKER = re.compile(r"<!-- addon-gazette-discovery:v[12] ([a-z0-9._!:/ -]+) -->")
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


def fingerprint(value):
    """A stable pseudonym, not encryption. Include the key type in each digest."""
    return hashlib.sha256(("gazette-discovery-v2:" + value).encode()).hexdigest()


@dataclass
class Notice:
    identities: set
    aliases: set

    @property
    def title(self):
        return f"[Discovery] Review a possible integration · {min(self.identities)[:12]}"


def notice(candidate):
    aliases = {"repo:" + repo for repo in candidate.repositories}
    aliases.update("name:" + candidate.entry[k].casefold() for k in ("name", "folder") if candidate.entry[k])
    return Notice(set(map(fingerprint, candidate.identities)), set(map(fingerprint, aliases)))


def prepare(records, projects, warnings, exclusions):
    """Resolve review evidence in the scanner. Only publish opaque matching keys."""
    groups = drafts.group(records, projects, enrich=True, warnings=warnings, excluded=exclusions)
    return [drafts.draft(group) for group in groups]


def save_notices(path, notices):
    values = [[sorted(c.identities), sorted(c.aliases)] for c in notices]
    path.write_text(json.dumps(values) + "\n", encoding="utf-8")


def read_notice(row):
    if (not isinstance(row, list) or len(row) != 2 or not all(isinstance(v, list) for v in row)
            or not row[0] or not all(isinstance(key, str) and re.fullmatch("[a-f0-9]{64}", key)
                                     for fields in row for key in fields)):
        raise ValueError("Invalid private review reference")
    return Notice(set(row[0]), set(row[1]))


def plan(candidate, tickets):
    """Compare v2 fingerprints with both historical cleartext and new markers."""
    existing = None
    for ticket in tickets:
        if candidate.identities & (ticket.notified | set(map(fingerprint, ticket.notified))):
            if ticket.closed or ticket.assigned:
                return "skip", ticket
            return "assign", ticket
        if (candidate.identities | candidate.aliases) & set(map(fingerprint, ticket.manual)):
            if ticket.closed:
                return "skip", ticket
            existing = existing or ticket
    return ("comment", existing) if existing else ("create", None)


def message(candidate, comment=False):
    marker = "<!-- addon-gazette-discovery:v2 " + " ".join(sorted(candidate.identities)) + " -->"
    intro = f"@{OWNER} " if comment else ""
    return (f"{marker}\n{intro}A stable package may include Addon Gazette. "
            f"[Review it locally]({drafts.HOME}/blob/main/docs/DIRECTORY.md#daily-discovery) "
            "before listing. Keep unreviewed names and evidence out of public comments.")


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


def run(write=False, public=False):
    if write:
        guard()
        public = True
    path = OUTPUT / ("notifications.json" if public else "candidates.json")
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Candidate artifact exceeds size limit")
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or len(records) > 5000:
        raise ValueError("Invalid candidate list")
    warnings = []
    if public:
        candidates = [read_notice(row) for row in records]
        unique = set()
        for candidate in candidates:
            if unique & candidate.identities:
                raise ValueError("Overlapping directory notifications")
            unique.update(candidate.identities)
    else:
        detailed = prepare(records, directory.load(), warnings, drafts.exclusions())
        candidates = list(map(notice, detailed))
    tickets = history() if candidates else []
    actions = [(*plan(candidate, tickets), candidate) for candidate in candidates]
    pending = sum(action != "skip" for action, _, _ in actions)
    lines = ["## Directory notifications" + ("" if write else " · preview"), "",
             f"{len(candidates)} unlisted addons · {len(actions) - pending} already handled", *warnings]
    previews, sent = [], 0
    for index, (action, ticket, candidate) in enumerate(actions):
        if write and action != "skip" and sent < LIMIT:
            publish(action, ticket, candidate)
            sent += 1
        if not public:
            link = f" [#{ticket.number}]({drafts.HOME}/issues/{ticket.number})" if ticket else ""
            # The maintainer needs the private checklist even after the generic issue was sent.
            previews.extend(["", f"## {detailed[index].title}{link}", "",
                             f"{candidate.title} · {action}", "", detailed[index].body])
    lines.insert(3, f"{sent} sent · {pending - sent} deferred" if write else f"{pending} pending")
    summary = "\n".join(lines) + "\n"
    if not public:
        (OUTPUT / "issue-previews.md").write_text(summary + "\n".join(previews), encoding="utf-8")
    elif not write:
        # Never pass references for already reviewed projects to the public artifact.
        save_notices(path, (c for action, _, c in actions if action != "skip"))
    if not write and (output := os.getenv("GITHUB_OUTPUT")):
        with Path(output).open("a", encoding="utf-8") as file:
            file.write(f"has_candidates={str(pending > 0).lower()}\n")
    if public and (step := os.getenv("GITHUB_STEP_SUMMARY")):
        with Path(step).open("a", encoding="utf-8") as file:
            file.write(summary)
    print(summary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="Read only pseudonymous review references")
    parser.add_argument("--publish", action="store_true", help="Write issues in the trusted main workflow")
    args = parser.parse_args(argv)
    try:
        run(args.publish, args.public or os.getenv("GITHUB_ACTIONS") == "true")
    except (ValueError, KeyError, TypeError, OSError, gh.GitHubError) as error:
        raise SystemExit(f"Directory notification failed: {error}") from None


if __name__ == "__main__":
    main()
