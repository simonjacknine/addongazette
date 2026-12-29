"""Move only the Action's floating tags, never the published versions or branches."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = "simonjacknine/addongazette"
VERSION = re.compile(r"v([1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-hotfix)?")
BASELINE = (1, 4, 2, False)


def version(tag):
    match = VERSION.fullmatch(tag)
    if match:
        return (*map(int, match.groups()[:3]), bool(match[4]))


def select(tag, releases):
    """Use version order even when release events arrive in the wrong order."""
    eligible = {v for name in releases if (v := version(name)) and v >= BASELINE}
    target = version(tag)
    if target not in eligible:
        raise ValueError("Choose a published, stable Gazette release from v1.4.2 onwards.")
    names = []
    if target == max(eligible):
        names.append("stable")
    if target == max(v for v in eligible if v[0] == target[0]):
        names.append(f"v{target[0]}")
    return names


def command(*args, **kwargs):
    return subprocess.check_output(args, cwd=ROOT, text=True, stderr=subprocess.PIPE,
                                   timeout=90, **kwargs).strip()


def api(path, query):
    return command("gh", "api", "--paginate", f"repos/{REPO}/{path}", "--jq", query).splitlines()


def verified(run, tag, sha):
    return (run["event"] == "push" and run["conclusion"] == "success"
            and run["head_branch"] == tag and run["head_sha"] == sha)


def refs():
    lines = command("git", "ls-remote", "origin", "refs/heads/stable", "refs/heads/v*",
                    "refs/tags/stable", "refs/tags/v*").splitlines()
    return {ref: sha for sha, ref in (line.split() for line in lines)}


def commit(remote, tag):
    ref = "refs/tags/" + tag
    return remote.get(ref + "^{}", remote.get(ref))


def distribution(tag, sha):
    """Reproducible Action snapshot. Never distribute the repository's own workflows."""
    command("git", "fetch", "--no-tags", "origin", f"refs/tags/{tag}")
    if command("git", "rev-parse", "FETCH_HEAD^{commit}") != sha:
        raise ValueError("Release tag changed during validation.")
    # Reuse the exact Git blobs and subtrees. Do not check out or execute release code.
    entries = command("git", "ls-tree", "-z", sha).split("\0")
    content = [item for item in entries if item and item.partition("\t")[2] != ".github"]
    tree = command("git", "mktree", "-z", input="\0".join(content) + "\0")
    timestamp = command("git", "show", "-s", "--format=%ct", sha) + " +0000"
    env = os.environ.copy()
    for role in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{role}_NAME"] = "github-actions[bot]"
        env[f"GIT_{role}_EMAIL"] = "41898282+github-actions[bot]@users.noreply.github.com"
        env[f"GIT_{role}_DATE"] = timestamp
    message = f"Addon Gazette Action {tag}\n\nSource: https://github.com/{REPO}/commit/{sha}"
    result = command("git", "commit-tree", tree, "-m", message, env=env)
    command("git", "diff", "--exit-code", "--no-ext-diff", sha, result, "--", ".", ":(exclude).github")
    return result


def rollback(tag, expected, remote):
    """Only restore aliases that still point at the explicitly named bad release."""
    target, current = version(tag), version(expected)
    if not current or not target or target < BASELINE or target >= current:
        raise ValueError("Rollback requires an older destination and the exact current release.")
    before = commit(remote, expected)
    if not before or before == commit(remote, tag):
        raise ValueError("Missing or indistinguishable release tags.")
    before = distribution(expected, before)
    names = []
    if commit(remote, "stable") == before:
        names.append("stable")
    if target[0] == current[0]:
        major = f"v{target[0]}"
        if commit(remote, major) == before:
            names.append(major)
    if not names:
        raise ValueError("The affected channels no longer point at the expected release.")
    return names


def updates(names, sha, remote):
    changes = {}
    for name in names:
        if not re.fullmatch(r"stable|v[1-9][0-9]*", name) or "refs/heads/" + name in remote:
            raise ValueError(f"Unsafe or ambiguous Action reference: {name}")
        ref = "refs/tags/" + name
        if commit(remote, name) != sha:
            changes[ref] = remote.get(ref, "")
    return changes


def push(changes, sha):
    # Empty expected values mean create only. A concurrent change rejects the entire push.
    command("git", "push", "--atomic", "--no-follow-tags",
            *(f"--force-with-lease={ref}:{old}" for ref, old in changes.items()),
            "origin", *(f"{sha}:{ref}" for ref in changes))


def report(text):
    print(text, flush=True)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as file:
            print(text, file=file)


def check_contract(sha, names, remote):
    # Only the read-only job imports PyYAML or reads manifests from other commits.
    if __package__:
        from .action_contract import BASELINE as original, compatible, contract
    else:
        from action_contract import BASELINE as original, compatible, contract

    def read(revision):
        source = command("gh", "api", f"repos/{REPO}/contents/action.yml?ref={revision}",
                         "-H", "Accept: application/vnd.github.raw+json")
        return contract(source)

    candidate = read(sha)
    compatible(candidate, original)
    for previous in {commit(remote, name) for name in names} - {None, sha}:
        compatible(candidate, read(previous))


def sync(event, payload):
    expected = ""
    if event == "release":
        release = payload["release"]
        if payload["action"] != "published" or release["draft"] or release["prerelease"]:
            raise ValueError("Expected a published stable release.")
        # A rerun of an old event must not undo an operator's rollback.
        if int(os.environ.get("GITHUB_RUN_ATTEMPT", "1")) != 1:
            raise ValueError("Use a fresh manual promotion to retry a release.")
        operation, tag = "promote", release["tag_name"]
    elif event == "workflow_dispatch" and os.environ["GITHUB_REF"] == "refs/heads/main":
        operation, tag = payload["inputs"]["operation"], payload["inputs"]["tag"]
        expected = payload["inputs"].get("expected", "")
    else:
        raise ValueError("Use the release event or dispatch the workflow on main.")
    if operation not in ("check", "promote", "rollback"):
        raise ValueError("Unknown operation.")
    if (operation == "rollback" and not expected) or (operation == "promote" and expected):
        raise ValueError("Supply the expected current release only for a rollback or its preview.")
    releases = api("releases?per_page=100",
                   ".[] | select(.published_at and .draft == false and .prerelease == false) | .tag_name")
    names = select(tag, releases)
    remote = refs()
    if expected:
        names = rollback(tag, expected, remote)
    if not names:
        report("A newer version already exists for these channels. No changes.")
        return
    sha = commit(remote, tag)
    if not sha or (event == "release" and sha != os.environ["GITHUB_SHA"]):
        raise ValueError("Missing or changed release tag.")
    runs = api("actions/workflows/providers.yml/runs?event=push&status=success&head_sha=" + sha,
               ".workflow_runs[] | {event,conclusion,head_branch,head_sha} | @json")
    if not any(verified(json.loads(run), tag, sha) for run in runs):
        raise ValueError("No successful Provider checks for this exact tag and commit.")
    package = distribution(tag, sha)
    changes = updates(names, package, remote)
    report(f"Verified `{tag}` at `{sha}` for {', '.join(names)}.")
    report(f"Action snapshot `{package}` contains the exact release files outside `.github/`.")
    for ref, old in changes.items():
        report(f"- `{ref}` from `{old or 'new'}` to `{package}`")
    spec = json.dumps([operation, expected, tag, sha, package, changes], sort_keys=True)
    plan = hashlib.sha256(spec.encode()).hexdigest()
    approved = os.environ.get("APPROVED_PLAN")
    if not approved:
        check_contract(sha, names, remote)
        if changes and operation != "check" and os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
                print(f"plan={plan}", file=file)
        report("Compatibility verified. No tags written in this job.")
        return
    if not changes or operation == "check" or plan != approved:
        raise ValueError("The tag update no longer matches the reviewed plan.")
    push(changes, package)
    after = refs()
    if any(after.get(ref) != package for ref in changes):
        raise ValueError("Unexpected remote state after push.")
    report("Verified the updated Action tags on GitHub.")


if __name__ == "__main__":
    try:
        if os.environ["GITHUB_REPOSITORY"] != REPO or os.environ["GITHUB_REPOSITORY_ID"] != "1477102888":
            raise ValueError("Only the upstream repository manages these tags.")
        sync(os.environ["GITHUB_EVENT_NAME"], json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
    except (ValueError, KeyError, subprocess.SubprocessError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr, file=sys.stderr)
        sys.exit(f"Action tags unchanged or unconfirmed: {error}")
