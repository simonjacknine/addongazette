#!/usr/bin/env python3
"""Opt-in local Git hooks for SimonJackNine's clones. Never echo identities."""

from pathlib import Path
import subprocess
import sys


NAME = "SimonJackNine"
EMAIL = "44604276+simonjacknine@users.noreply.github.com"
ERROR = "Gazette blocked a Git identity. Check the local author, committer and tagger privately."


def git(*args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], stderr=subprocess.DEVNULL, text=True
    ).strip()


def check(name, email, *, owner=False):
    if owner or email.lower() == EMAIL:
        valid = name == NAME and email.lower() == EMAIL
    else:
        # Keep GitHub-generated merges and contributors' noreply identities intact.
        valid = email.lower().endswith("@users.noreply.github.com") or email == "noreply@github.com"
    if not valid:
        raise SystemExit(ERROR)


def identity():
    for role in ("AUTHOR", "COMMITTER"):
        ident = git("var", "GIT_" + role + "_IDENT")
        name, email = ident.rsplit(" <", 1)
        check(name, email.split(">")[0], owner=role == "COMMITTER")


def outgoing(remote, lines):
    for line in lines:
        _, tip, _, previous = line.split()
        if not tip.strip("0"):
            continue  # Deletion
        while git("cat-file", "-t", tip) == "tag":
            headers = git("cat-file", "tag", tip).split("\n\n", 1)[0].splitlines()
            for field in headers:
                if field.startswith("tagger "):
                    name, email = field[7:].rsplit(" <", 1)
                    check(name, email.split(">")[0])
            tip = headers[0].split()[1]
        args = [tip, "--not", "--remotes=" + remote]
        if previous.strip("0") and subprocess.run(
            ["git", "cat-file", "-e", previous], stderr=subprocess.DEVNULL
        ).returncode == 0:
            args.append(previous)
        for record in git("log", "--format=%an%x00%ae%x00%cn%x00%ce", *args, "--").splitlines():
            author, address, committer, contact = record.split("\0")
            check(author, address)
            check(committer, contact)


if __name__ == "__main__":
    try:
        if Path(sys.argv[0]).name == "pre-push":
            outgoing(sys.argv[1], sys.stdin)
        else:
            identity()
    except (OSError, ValueError, IndexError, subprocess.CalledProcessError):
        sys.exit("Gazette could not verify Git metadata. Check the local Git setup before retrying.")
