"""Explicit release input sources. Never fall back to a raw commit log."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

if __package__:
    from .history import git, key
else:
    from history import git, key


def arguments(parser):
    parser.add_argument(
        "--source", default="changelog",
        choices=["changelog", "notes", "github", "tag", "commits", "bigwigs"],
    )
    parser.add_argument("--release-file", type=Path, help="GitHub release or release event JSON")
    parser.add_argument(
        "--allow-drafts", action="store_true", help="accept explicit GitHub release drafts"
    )
    parser.add_argument("--tag-suffix", help="strip one literal suffix, e.g. --tag-suffix=-hotfix")
    parser.add_argument("--repository", help="GitHub owner/repo for gh api")
    parser.add_argument("--from-tag", help="exclusive start tag for Conventional Commits")


def target_version(tag, suffix):
    version = key(tag)
    if suffix is not None:
        if not re.fullmatch(r"[-+][A-Za-z0-9][A-Za-z0-9.-]{0,62}", suffix):
            raise ValueError("Use a literal tag suffix such as --tag-suffix=-hotfix")
        version = version.removesuffix(suffix)
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise ValueError("Tag must be X.Y.Z with or without the configured tag suffix")
    return version


def github(args, tag, read_source):
    if args.release_file:
        obj = json.loads(read_source(args.release_file))
    else:
        repo = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", repo):
            raise ValueError("Provide --repository owner/repo or --release-file for GitHub")
        endpoint = f"repos/{repo}/releases/tags/{quote(tag, safe='')}"
        command = ["gh", "api", endpoint]
        if args.allow_drafts:
            # The by-tag endpoint only exposes published releases.
            command = [
                "gh",
                "api",
                f"repos/{repo}/releases?per_page=100",
                "--paginate",
                "--jq",
                f".[] | select(.tag_name == {json.dumps(tag)}) | {{tag_name,draft,body}} | @json",
            ]
        result = subprocess.run(command, capture_output=True, timeout=30, check=False)
        if result.returncode:
            raise ValueError(
                "Cannot read the GitHub release. Check gh authentication and the exact tag."
            )
        if args.allow_drafts:
            matches = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
            if len(matches) != 1:
                raise ValueError(
                    "Expected exactly one visible GitHub release for this tag. Check draft access or use --release-file."
                )
            obj = matches[0]
        else:
            obj = json.loads(result.stdout)
    if isinstance(obj, dict):
        obj = obj.get("release", obj)
    if not isinstance(obj, dict) or obj.get("tag_name") != tag:
        raise ValueError("GitHub release tag must match the requested tag exactly")
    if obj.get("draft") is not False and not (args.allow_drafts and obj.get("draft") is True):
        raise ValueError("Cannot import a draft or unconfirmed GitHub release")
    if obj["draft"]:
        print("WARNING · Using unpublished GitHub draft notes.", file=sys.stderr)
    if not isinstance(obj.get("body"), str) or not obj["body"].strip():
        raise ValueError("Missing GitHub release body")
    return obj["body"]


def tag_ref(tag):
    ref = "refs/tags/" + tag
    try:
        git("check-ref-format", ref)
        git("show-ref", "--verify", "--quiet", ref)
    except ValueError as exc:
        raise ValueError("Invalid or missing local tag. Fetch the tags and history first.") from exc
    return ref


def annotation(tag):
    ref = tag_ref(tag)
    if git("cat-file", "-t", ref).strip() != b"tag":
        raise ValueError(
            "Use an annotated tag with release notes. Lightweight tags have no message."
        )
    body = git("cat-file", "tag", ref).split(b"\n\n", 1)
    if len(body) != 2:
        raise ValueError("Empty annotated tag")
    return re.split(
        r"^-----BEGIN (?:PGP SIGNATURE|PGP MESSAGE|SSH SIGNATURE|SIGNED MESSAGE)-----",
        body[1].decode(),
        maxsplit=1,
        flags=re.MULTILINE,
    )[0]


def conventional_change(title, body=""):
    kinds = {
        "feat": "Added",
        "fix": "Fixed",
        "perf": "Changed",
        "refactor": "Changed",
        "revert": "Important",
    }
    match = re.fullmatch(r"([a-z]+)(?:\([^()]+\))?(!)?:\s+(.+)", title)
    if not match or match[1] not in kinds:
        return None
    breaking = match[2] or re.search(r"^BREAKING[ -]CHANGE:", body, re.MULTILINE)
    return ("Important" if breaking else kinds[match[1]]), match[3]


def conventional(start, tag):
    if not start:
        raise ValueError("Choose --from-tag explicitly for a Conventional Commits range")

    def commit(name):
        return git("rev-parse", "--verify", tag_ref(name) + "^{commit}").decode().strip()

    first, last = commit(start), commit(tag)
    try:
        git("merge-base", "--is-ancestor", first, last)
    except ValueError as exc:
        raise ValueError(
            "The start tag must be an ancestor of the target. Fetch full history."
        ) from exc
    raw = git(
        "log",
        "--reverse",
        "--no-merges",
        "--no-show-signature",
        "--format=%B",
        "-z",
        first + ".." + last,
        "--",
    ).decode()
    notes = []
    for message in raw.split("\0"):
        title, _, body = message.partition("\n")
        change = conventional_change(title, body)
        if change:
            kind, text = change
            notes.extend(["### " + kind, "- " + text])
    if not notes:
        raise ValueError("No supported Conventional Commits in this tag range")
    return "\n".join(notes)


def bigwigs(source, path, target, suffix):
    """Convert one Packager-generated release to the shared Markdown format."""
    lines = ((n, line.rstrip()) for n, line in enumerate(source.split("\n"), 1) if line.strip())
    _, project = next(lines, (1, ""))
    number, header = next(lines, (1, ""))
    match = re.fullmatch(
        r"## (?:\[([^\s\[\]]+)\]\(https?://\S+\)|([^\s\[\]]+)) \((\d{4}-\d{2}-\d{2})\)",
        header,
    )
    if not project.startswith("# ") or not match:
        raise ValueError(f"{path}:{number} · Expected BigWigs project and version headings")
    if target_version(match[1] or match[2], suffix) != target:
        raise ValueError(f"{path}:{number} · BigWigs version differs from the target")
    notes = []
    links = False
    for number, line in lines:
        if not notes and not links and re.fullmatch(
            r"\[Full Changelog\]\(https?://\S+\)(?: \[Previous Releases\]\(https?://\S+\))?", line
        ):
            links = True
            continue
        # Check indentation before stripping whitespace. Nested lists in commit
        # bodies must never be treated as additional commit subjects.
        if notes and line.startswith("  "):
            continue
        if not line.startswith("- "):
            raise ValueError(f"{path}:{number} · Expected a BigWigs commit bullet")
        if len(notes) >= 192:
            raise ValueError(f"{path}:{number} · More than 192 changes. Use curated notes.")
        title = line[2:].strip().replace(r"\_", "_")
        kind, text = conventional_change(title) or ("Changed", title)
        notes.append(f"### {kind}\n- {text}")
    if not notes:
        raise ValueError(f"{path} · BigWigs changelog is empty")
    # Keep the date and let the shared parser validate it, the version and the changes.
    return f"## [{target}] - {match[3]}\n" + "\n".join(notes)


def requests(args, files, release_tag, target, read_source):
    if args.source != "changelog" and not release_tag:
        raise ValueError("Provide a tag or final TOC version for a single release")
    if args.source != "github" and (args.release_file or args.repository or args.allow_drafts):
        raise ValueError("--release-file, --repository and --allow-drafts require --source github")
    if args.source != "commits" and args.from_tag:
        raise ValueError("--from-tag requires --source commits")
    for lang, path in files.items():
        name = str(path)
        body_version = "" if args.source == "changelog" else target
        if lang != args.content_locale or args.source in ("changelog", "notes"):
            text = read_source(path)
        elif args.source == "bigwigs":
            text = bigwigs(read_source(path), path, target, args.tag_suffix)
            body_version = ""
        elif args.source == "github":
            text = github(args, release_tag, read_source)
            name = str(args.release_file or "GitHub release")
        elif args.source == "tag":
            text = annotation(release_tag)
            name = "annotated tag"
        else:
            text = conventional(args.from_tag, release_tag)
            name = "Conventional Commits"
        if len(text.encode()) > 8 * 1024 * 1024:
            raise ValueError("Release notes exceed 8 MiB")
        yield {
            "file": name,
            "github": args.source == "github",
            "source": text,
            "numeric": args.id_strategy == "numeric",
            "target": target,
            "tagSuffix": args.tag_suffix if args.source == "changelog" else None,
            "bodyVersion": body_version,
        }
