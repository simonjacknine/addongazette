"""Explicit release input sources. Never fall back to a raw commit log."""

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

from history import git, key


def arguments(parser):
    parser.add_argument(
        "--source", default="changelog", choices=["changelog", "notes", "github", "tag", "commits"]
    )
    parser.add_argument("--release-file", type=Path, help="GitHub release or release event JSON")
    parser.add_argument("--repository", help="GitHub owner/repo for gh api")
    parser.add_argument("--from-tag", help="exclusive start tag for Conventional Commits")


def github(args, tag, read_source):
    if args.release_file:
        obj = json.loads(read_source(args.release_file))
    else:
        repo = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", repo):
            raise ValueError("Provide --repository owner/repo or --release-file for GitHub")
        endpoint = f"repos/{repo}/releases/tags/{quote(tag, safe='')}"
        result = subprocess.run(
            ["gh", "api", endpoint], capture_output=True, timeout=30, check=False
        )
        if result.returncode:
            raise ValueError(
                "Cannot read the GitHub release. Check gh authentication and the exact tag."
            )
        obj = json.loads(result.stdout)
    if isinstance(obj, dict):
        obj = obj.get("release", obj)
    if not isinstance(obj, dict) or obj.get("tag_name") != tag:
        raise ValueError("GitHub release tag must match the requested tag exactly")
    if obj.get("draft") is not False:
        raise ValueError("Cannot import a draft or unconfirmed GitHub release")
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
    kinds = {
        "feat": "Added",
        "fix": "Fixed",
        "perf": "Changed",
        "refactor": "Changed",
        "revert": "Important",
    }
    notes = []
    for message in raw.split("\0"):
        title, _, body = message.partition("\n")
        match = re.fullmatch(r"([a-z]+)(?:\([^()]+\))?(!)?:\s+(.+)", title)
        if not match or match[1] not in kinds:
            continue
        breaking = match[2] or re.search(r"^BREAKING[ -]CHANGE:", body, re.MULTILINE)
        kind = "Important" if breaking else kinds[match[1]]
        notes.extend(["### " + kind, "- " + match[3]])
    if not notes:
        raise ValueError("No supported Conventional Commits in this tag range")
    return "\n".join(notes)


def requests(args, files, release_tag, read_source):
    if args.source != "changelog" and not release_tag:
        raise ValueError("Provide a tag or final TOC version for a single release")
    if args.source != "github" and (args.release_file or args.repository):
        raise ValueError("--release-file and --repository require --source github")
    if args.source != "commits" and args.from_tag:
        raise ValueError("--from-tag requires --source commits")
    target = key(release_tag)
    for lang, path in files.items():
        name = str(path)
        if lang != args.content_locale or args.source in ("changelog", "notes"):
            text = read_source(path)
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
            "source": text,
            "numeric": args.id_strategy == "numeric",
            "target": target,
            "bodyVersion": "" if args.source == "changelog" else target,
        }
