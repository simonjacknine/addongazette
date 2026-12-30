"""Release ID ledger. A single shared publishing order applies to every locale."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_ID = 2147483647
BUDGET = 512 * 1024


def snapshot(name, releases, profile, markdown):
    """Export data only, from the isolated validator, including older v1 formats."""
    prefix = f"Interface/AddOns/{name}/"
    profile = dict(profile.items()) if profile is not None else {}
    if isinstance(profile.get("logo"), str):
        profile["logo"] = profile["logo"].removeprefix(prefix)
    rows, rendered = [], {}
    for key in sorted(releases.keys()):
        old = releases[key]
        row = {
            k: old[k] for k in ("id", "version", "date", "headline", "locale", "yanked") if old[k] is not None
        }
        lines = [old.lines[i] for i in range(1, len(old.lines) + 1)]
        if markdown[key] is not None:
            row["markdown"] = markdown[key]
            rendered[str(key)] = lines
        elif old.kinds is not None:
            row["changes"] = [
                {"type": old.kinds[i], "text": text} for i, text in enumerate(lines, 1)
            ]
        elif old.blocks is not None:
            blocks = []
            for i, text in enumerate(lines, 1):
                block = dict(old.blocks[i].items())
                if "italicFont" in block:
                    block["italic"] = True
                    block["italicFont"] = block["italicFont"].removeprefix(prefix)
                blocks.append(dict(block, text=text))
            row["blocks"] = blocks
        else:
            row["lines"] = lines
        rows.append(row)
    return {"profile": profile, "rows": rows, "rendered": rendered}


def encode(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2).encode() + b"\n"


def digests(notes):
    return {lang: hashlib.sha256(encode(note)).hexdigest() for lang, note in notes.items()}


def write_atomic(path, data, *, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    scratch = Path(tmp.name)
    try:
        if not private:
            scratch.chmod(0o644)
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def git(*args, data=None, bot=False):
    cmd = ["git", *args]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    if bot:
        # Inherited author/committer variables take precedence over -c user.*.
        for role in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{role}_NAME"] = "Gazette Release"
            env[f"GIT_{role}_EMAIL"] = "41898282+github-actions[bot]@users.noreply.github.com"
    job = subprocess.run(
        cmd,
        input=data,
        capture_output=True,
        timeout=40,
        env=env,
    )
    if job.returncode:
        if "push" in args:
            raise ValueError(
                "State push rejected (parallel release or permissions). Re-read the branch and retry."
            )
        raise ValueError(f"Git {args[0]} failed. Check the checkout, refs and permissions.")
    return job.stdout


class Store:
    """Compare-and-swap a local file or a separate, fast-forward-only Git ref."""

    def __init__(self, path, branch):
        self.path, self.branch, self.head, self.before = path, branch, None, None
        if branch:
            if not re.fullmatch(r"gazette-state/!*[A-Za-z0-9_-]+", branch):
                raise ValueError("State branch must use gazette-state/NAME")
            self.ref = "refs/heads/" + branch
            found = git("ls-remote", "--refs", "origin", self.ref).split()
            if found:
                self.head = found[0].decode()
                git("fetch", "--no-tags", "--no-write-fetch-head", "origin", self.ref)
                if git("ls-tree", "--name-only", self.head).strip() != b"gazette.json":
                    raise ValueError("Unexpected files on state branch")
                self.before = git("show", self.head + ":gazette.json")
        elif path:
            if path.is_symlink():
                raise ValueError("Refusing a state symlink")
            if path.exists():
                self.before = path.read_bytes()

    def load(self, identity, init):
        if self.before is None:
            if not init:
                raise ValueError(
                    "Missing state. Restore the published ledger or use --init-state once."
                )
            return dict(identity, entries=[], profiles={})
        if init:
            raise ValueError("State already exists. Omit --init-state.")
        obj = json.loads(self.before)
        if (
            not isinstance(obj, dict)
            or obj.pop("checksum", None) != hashlib.sha256(encode(obj)).hexdigest()
        ):
            raise ValueError("Invalid state checksum")
        if any(obj.get(k) != v for k, v in identity.items()):
            raise ValueError("State belongs to a different addon, strategy or set of languages")
        if not isinstance(obj.get("entries"), list) or not obj["entries"]:
            raise ValueError("Empty state. Restore the published ledger.")
        anchor = 0
        for entry in obj["entries"]:
            if (
                not isinstance(entry, dict)
                or type(entry.get("id")) is not int
                or not anchor < entry["id"] <= MAX_ID
                or not isinstance(entry.get("version"), str)
                or not isinstance(entry.get("notes"), dict)
                or sorted(entry["notes"]) != identity["languages"]
                or entry.get("sha256") != digests(entry["notes"])
            ):
                raise ValueError("Invalid release in state. Restore the published ledger.")
            anchor = entry["id"]
        return obj

    def commit(self, state):
        data = encode(dict(state, checksum=hashlib.sha256(encode(state)).hexdigest()))
        if data == self.before:
            return
        if self.branch:
            blob = git("hash-object", "-w", "--stdin", data=data).strip()
            tree = git("mktree", data=b"100644 blob " + blob + b"\tgazette.json\n").strip().decode()
            parents = ["-p", self.head] if self.head else []
            commit = (
                git(
                    "commit-tree",
                    tree,
                    *parents,
                    "-m",
                    "Reserve Gazette release IDs",
                    bot=True,
                )
                .strip()
                .decode()
            )
            # A competing writer creates a sibling commit. Ordinary push refuses it.
            git("push", "origin", commit + ":" + self.ref)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lock = self.path.with_name(self.path.name + ".lock")
            try:
                lock.mkdir()
            except FileExistsError as exc:
                raise ValueError("Another process holds the state lock") from exc
            try:
                now = self.path.read_bytes() if self.path.exists() else None
                if now != self.before:
                    raise ValueError("Concurrent state update. Retry the build.")
                write_atomic(self.path, data)
            finally:
                lock.rmdir()


def key(version):
    return re.sub(r"^v(?=[0-9])", "", version.strip()) if version else ""


def seed(state, snapshots):
    # A previous standalone provider can have format and ID choices not
    # expressible by Markdown. Freeze its selected representation verbatim.
    for lang, old in snapshots.items():
        if old["profile"].get("locale", lang) != lang:
            raise ValueError(
                f"Previous provider locale differs from {lang}. Check the language inputs."
            )
        state["profiles"][lang] = old["profile"]
        if not state["entries"]:
            state["entries"] = [
                dict(id=r["id"], version=r["version"], legacy=True, notes={}) for r in old["rows"]
            ]
        for entry, row in zip(state["entries"], old["rows"], strict=True):
            if (entry["id"], entry["version"]) != (row["id"], row["version"]):
                raise ValueError("Cannot migrate different IDs per language")
            entry["notes"][lang] = {k: v for k, v in row.items() if k not in ("id", "version")}
    for entry in state["entries"]:
        entry["sha256"] = digests(entry["notes"])


def canonical_types(note):
    """Compare v1 spellings without modifying checksummed snapshots."""
    if "changes" not in note:
        return note
    aliases = {"new": "added", "improved": "changed"}
    return dict(note, changes=[
        dict(c, type=aliases.get(c["type"], c["type"])) for c in note["changes"]
    ])


def check_legacy(entry, notes, capture):
    """Keep immutable snapshots authoritative even for lossy Markdown exports."""
    # Withdrawal is tracked separately. A new withdrawal never edits the text.
    content = {lang: {k: v for k, v in note.items() if k != "yanked"} for lang, note in notes.items()}
    hashes = digests(content)
    if capture:
        entry["markdownSha256"] = hashes
        return
    expected = entry.get("markdownSha256")
    changed = []
    for lang, note in content.items():
        if expected is not None:
            different = hashes[lang] != expected.get(lang)
            if different and "changes" in note:
                # A legacy digest may have been produced by the v1 importer.
                old = {"added": "new", "changed": "improved"}
                previous = dict(note, changes=[
                    dict(c, type=old.get(c["type"], c["type"])) for c in note["changes"]
                ])
                different = digests({lang: previous})[lang] != expected.get(lang)
        else:
            # Older ledgers predate Markdown headlines. Compare supplied fields
            # without changing the ledger or assuming a missing headline is an edit.
            original = canonical_types(entry["notes"][lang])
            different = any(original.get(k) != v for k, v in note.items())
        if different:
            changed.append(lang)
    if changed:
        print(
            f"WARNING · Ignoring Markdown changes for legacy ID {entry['id']} "
            f"({', '.join(sorted(changed))}). The snapshot wins. Publish a new version.",
            file=sys.stderr,
        )


def merge(state, languages, target, toc_version, capture_legacy=False):
    """Resolve the target in one publication order, independently of locale order."""
    numeric = state["strategy"] == "numeric"
    entries = state["entries"]
    index = {key(e["version"]): e for e in entries}
    anchor = entries[-1]["id"] if entries else 0
    if len(index) != len(entries):
        raise ValueError("Ambiguous published version in ledger")
    base = languages[state["fallback"]]
    if not numeric:
        if target:
            pos = next((i for i, row in enumerate(base) if row["version"] == target), None)
            if pos is None:
                raise ValueError(f"Release {target} not found")
            base = base[pos:]
        base = list(reversed(base))
    available = {r["version"] for r in base}
    translated = {lang: {r["version"]: r for r in rows} for lang, rows in languages.items()}
    for lang, rows in translated.items():
        if not available.issubset(rows) or set(rows) != {
            r["version"] for r in languages[state["fallback"]]
        }:
            raise ValueError(f"{lang} versions differ from the default language")
    last = 0
    for row in base:
        version = row["version"]
        existing = index.get(version)
        release_id = row["id"] if numeric else (existing["id"] if existing else anchor + 1)
        if release_id <= last or (not existing and release_id <= anchor):
            raise ValueError(
                f"New or reordered version {version} below published ID. Keep newest-first order."
            )
        if release_id > MAX_ID:
            raise ValueError("No more release IDs available")
        last = release_id
        if existing and existing["id"] != release_id:
            raise ValueError(f"ID mismatch for published {version}")
        notes = {}
        for lang, rows in translated.items():
            notes[lang] = {
                k: v for k, v in rows[version].items() if k not in ("line", "version", "id")
            }
        # Withdrawal is a one-way status transition. Never change published text or IDs.
        withdrawn = {bool(note.get("yanked")) for note in notes.values()}
        if len(withdrawn) != 1:
            raise ValueError(f"{version} must have the same [YANKED] status in all languages")
        if existing:
            prior = existing["notes"]
            if any(note.get("yanked") for note in prior.values()) and True not in withdrawn:
                raise ValueError(f"Cannot restore a [YANKED] version {version}")
            if True in withdrawn and not all(note.get("yanked") for note in prior.values()):
                existing["notes"] = {lang: dict(note, yanked=True) for lang, note in prior.items()}
                existing["sha256"] = digests(existing["notes"])
        if existing and existing.get("legacy"):
            check_legacy(existing, notes, capture_legacy)
            continue
        for lang, note in notes.items():
            if lang in state["profiles"] and not state["profiles"][lang].get("locale"):
                note["locale"] = lang
        if existing:
            if any(canonical_types(existing["notes"][lang]) != note for lang, note in notes.items()):
                raise ValueError(f"Changed published notes for {version}. Publish a new version.")
        else:
            display = "v" + version if toc_version and key(toc_version) != toc_version else version
            entry = dict(id=release_id, version=display, notes=notes, sha256=digests(notes))
            entries.append(entry)
            index[version] = entry
            anchor = release_id
    selected = [e for e in entries if e["id"] <= last]
    if not selected or (target and key(selected[-1]["version"]) != target):
        raise ValueError("Selected release not found")
    if any(note.get("yanked") for note in selected[-1]["notes"].values()):
        raise ValueError("Selected version is [YANKED]")
    if toc_version and selected[-1]["version"] != toc_version:
        raise ValueError("TOC version differs from currentVersion")
    return selected


def weight(note):
    if "markdown" in note:
        return len(note["markdown"].encode())
    if "lines" in note:
        return sum(len(t.encode()) for t in note["lines"])
    return sum(len(c["text"].encode()) for c in note.get("changes", note.get("blocks", [])))


def retain(entries, limit):
    cap = 256 if limit in ("auto", "all") else int(limit)
    if not 1 <= cap <= 256:
        raise ValueError("history-limit must be auto, all or 1–256")
    totals = {}
    count = 0
    for entry in reversed(entries):
        for lang, note in entry["notes"].items():
            totals[lang] = totals.get(lang, 0) + weight(note)
        if count == cap or max(totals.values()) > BUDGET:
            break
        count += 1
    if not count:
        raise ValueError("Installed release exceeds 512 KiB")
    if count != len(entries):
        if limit == "all":
            raise ValueError("History exceeds 256 releases or 512 KiB")
        print(
            f"Gazette trimmed {len(entries) - count} oldest release(s). First retained ID {entries[-count]['id']}.",
            file=sys.stderr,
        )
    return entries[-count:]
