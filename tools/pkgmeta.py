"""Read the line-oriented .pkgmeta subset understood by BigWigs release.sh.

Do not serialize the file as generic YAML. BigWigs expects indented block lists
and reads several properties differently from a full YAML parser.
"""

import re
from fnmatch import fnmatchcase
from pathlib import Path

SLUG = "addon-gazette"
LISTS = {
    "plain-copy", "ignore", "optional-dependencies", "required-dependencies",
    "embedded-libraries", "tools-used",
}
SECTIONS = LISTS | {"package-as", "move-folders", "manual-changelog", "externals"}


def _relative(value):
    unsafe = any(part in {"", ".", "..", ".git"} for part in value.split("/"))
    if unsafe or any(c in value for c in "\\:\r\n\0"):
        raise ValueError(f".pkgmeta: expected a relative project path, got {value!r}")
    return value


def _metadata_path(root, path):
    # BigWigs checks .pkgmeta first, then pkgmeta.yaml. Only the default may be new.
    candidate = root / (path or ".pkgmeta")
    if path is None and not candidate.exists() and not candidate.is_symlink():
        fallback = root / "pkgmeta.yaml"
        if fallback.exists() or fallback.is_symlink():
            candidate = fallback
    if not candidate.is_relative_to(root):
        raise ValueError("Keep the BigWigs .pkgmeta inside the checkout")
    relative = candidate.relative_to(root)
    _relative(relative.as_posix())
    current = root
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise ValueError(f"Refusing a .pkgmeta symlink: {current}")
    if (path is not None or candidate.exists()) and not candidate.is_file():
        raise ValueError(f"BigWigs configuration missing or not a file: {candidate}")
    return candidate


def _value(value):
    value = value.lstrip(" ")
    if value != value.rstrip():
        raise ValueError(".pkgmeta: remove trailing whitespace from the value")
    if value.startswith(("'", '"')):
        if len(value) < 2 or value[-1] != value[0]:
            raise ValueError(".pkgmeta: use a single scalar per line with matching quotes")
        value = value[1:-1]
    return value


class PkgMeta:
    def __init__(self, root: Path, path: Path | None = None):
        self.path = _metadata_path(root.resolve(), path)
        self.text = self.path.read_bytes().decode("utf-8") if self.path.exists() else ""
        self.package = self.changelog = None
        self.moves = {}
        self._lists = {key: [] for key in LISTS}
        self._insert = {}
        self._parse()

    def _parse(self):
        seen = set()
        section = None
        for number, line in enumerate(self.text.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            location = f"{self.path.name}:{number}"
            if line.lstrip(" ").startswith("\t") or line.startswith("\ufeff"):
                raise ValueError(f"{location}: BigWigs requires spaces and UTF-8 without BOM")
            body = line.lstrip(" ")
            indent = len(line) - len(body)
            key, colon, raw = body.partition(":")
            if not indent:
                if body == "---" and not seen:
                    continue
                if not colon or not re.fullmatch(r"[a-zA-Z0-9_-]+", key):
                    raise ValueError(f"{location}: expected a top-level BigWigs directive")
                section = key
                if section not in SECTIONS:
                    continue
                if section in seen:
                    raise ValueError(f"{location}: duplicate {section} section")
                seen.add(section)
                value = "" if raw.lstrip().startswith("#") else _value(raw)
                if section == "package-as":
                    if not re.fullmatch(r"!*[A-Za-z0-9_][A-Za-z0-9_-]*", value):
                        raise ValueError(f"{location}: invalid package-as name")
                    self.package = value
                elif section == "manual-changelog" and value:
                    self.changelog = _relative(value)
                elif value:
                    raise ValueError(f"{location}: use an indented block for {section}")
                elif section in LISTS:
                    self._insert[section] = (number, 2)
            elif section is None or key in SECTIONS:
                raise ValueError(f"{location}: BigWigs directives must start at column one")
            elif section in LISTS:
                entries = self._lists[section]
                if not body.startswith("- ") or (entries and indent != self._insert[section][1]):
                    raise ValueError(f"{location}: use a consistently indented list for {section}")
                raw_item = body[2:]
                scalar = re.split(r"\s+#", raw_item, 1)[0].rstrip()
                item = _value(scalar)
                relation = section not in {"ignore", "plain-copy"}
                if not item or (relation and not re.fullmatch(r"[\w.-]+", item, re.ASCII)):
                    raise ValueError(f"{location}: put each {section} entry on a separate line")
                # BigWigs reads trailing text literally, even for dependency slugs.
                # A stray double quote in the copy filters can produce an empty addon.
                if raw_item == scalar:
                    entries.append(item)
                elif relation or scalar.lstrip().startswith('"') or raw_item.endswith('"'):
                    raise ValueError(
                        f"{location}: BigWigs misreads {section} entries with trailing text. "
                        "Move comments to their own line and remove trailing whitespace."
                    )
                self._insert[section] = (number, indent)
            elif section == "move-folders":
                if not colon or key in self.moves:
                    raise ValueError(f"{location}: invalid or duplicate move-folders entry")
                self.moves[_relative(key)] = _relative(_value(raw))
            elif section == "manual-changelog" and key == "filename":
                if self.changelog:
                    raise ValueError(f"{location}: duplicate manual-changelog filename")
                self.changelog = _relative(_value(raw))
            elif section == "externals":
                # External libraries override any explicitly supplied CurseForge relation.
                value = raw.strip().strip("'\"").lower()
                if (key == "curse-slug" and value == SLUG) or re.match(
                    rf"https://repos\.(?:curseforge|wowace)\.com/wow/{SLUG}(?:/|$)", value
                ):
                    self._lists["embedded-libraries"].append(SLUG)
        if "manual-changelog" in seen and not self.changelog:
            raise ValueError(".pkgmeta: manual-changelog needs a filename")

    def _matches(self, section, path):
        # BigWigs matches globs against the whole relative path, including slashes.
        for item in self._lists[section]:
            pattern = item.removesuffix("/*")
            if fnmatchcase(path, pattern) or fnmatchcase(path, pattern + "/*"):
                return True
        return False

    def ignored(self, path: str) -> bool:
        return any(part.startswith(".") for part in path.split("/")) or self._matches("ignore", path)

    def plain_copy(self, path: str) -> bool:
        return self._matches("plain-copy", path)

    def update(self, provider: str, dependency: bool = True, *, package: str | None = None) -> str:
        """Return the merged text without touching the checkout or changing existing relations."""
        if not re.fullmatch(r"[!\w./-]+", _relative(provider), re.ASCII):
            raise ValueError(".pkgmeta: use a simple relative provider path")
        if self.ignored(provider):
            raise ValueError(f".pkgmeta: BigWigs would ignore {provider}. Check ignore and dotfiles.")
        for section in ("required-dependencies", "embedded-libraries", "tools-used"):
            if SLUG in (entry.lower() for entry in self._lists[section]):
                raise ValueError(f".pkgmeta: remove the conflicting {SLUG} relation in {section}")

        additions = {}
        if not self.plain_copy(provider):
            additions["plain-copy"] = f"'{provider}'" if provider.startswith("!") else provider
        if dependency and SLUG not in (v.lower() for v in self._lists["optional-dependencies"]):
            additions["optional-dependencies"] = SLUG

        lines = self.text.splitlines(keepends=True)
        newline = "\r\n" if "\r\n" in self.text else "\n"
        if package and not self.package:
            if not re.fullmatch(r"!*[A-Za-z0-9_][A-Za-z0-9_-]*", package):
                raise ValueError("Invalid package-as name")
            if lines and not lines[-1].endswith("\n"):
                lines.append(newline)
            value = f"'{package}'" if package.startswith("!") else package
            lines.append(f"package-as: {value}{newline}")
        for section, item in additions.items():
            if section in self._insert:
                index, indent = self._insert[section]
                block = lines[index - 1]
                entry = " " * indent + "- " + item
                lines[index - 1] += entry + newline if block.endswith("\n") else newline + entry
            else:
                if lines and not lines[-1].endswith("\n"):
                    lines.append(newline)
                lines.append(f"{section}:{newline}  - {item}{newline}")
        return "".join(lines)
