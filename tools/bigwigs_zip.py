"""Verify every BigWigs ZIP against one trusted provider and the shipped manifests."""

import glob
import hashlib
import posixpath
import re
import stat
import zipfile
import zlib
from pathlib import Path

if __package__:
    from .generate import validate_file
else:
    from generate import validate_file


# Game-specific TOCs recognized by BigWigs Packager 2.7.0 (including WoW Forever).
_FLAVOR = re.compile(r"[-_](Mainline|Classic|Vanilla|BCC|TBC|Wrath|WOTLKC|Cata|Mists|Camelot)$", re.IGNORECASE)
_MAX_TEXT = 8 * 1024 * 1024


def toc_folder(filename: str) -> str | None:
    """Infer an addon folder. An explicit package name takes precedence over suffixes."""
    if not filename.lower().endswith(".toc"):
        return None
    name = _FLAVOR.sub("", filename[:-4])
    if len(name) <= 128 and re.fullmatch(r"!*[A-Za-z0-9_-]+", name):
        return name
    return None


def _check_path(name):
    if (len(name) > 4096 or not name.isprintable() or "\\" in name or ":" in name
            or any(not part or part.endswith((".", " ")) for part in name.split("/"))):
        raise ValueError(f"Unsafe ZIP path {name!r}")


def _members(archive):
    """Reject file/directory conflicts and case aliases before looking up exact names."""
    paths, seen, files = {}, set(), {}
    for info in archive.infolist():
        name = info.filename.removesuffix("/")
        _check_path(name)
        kind = stat.S_IFMT(info.external_attr >> 16)
        if info.orig_filename != info.filename or kind not in (
            0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG
        ):
            raise ValueError(f"Unsafe ZIP entry {name!r}")
        if name in seen:
            raise ValueError(f"Duplicate ZIP entry {name}")
        seen.add(name)
        # Also compare implicit directories, e.g. Atlas/One.lua and atlas/Two.lua.
        current, directory = name, info.is_dir()
        while current:
            key = current.casefold()
            if key in paths:
                if paths[key] != (current, directory):
                    raise ValueError(f"Ambiguous ZIP path {current}")
                break
            paths[key] = (current, directory)
            current = current.rpartition("/")[0]
            directory = True
        if not info.is_dir():
            files[name] = info
    return files


def _manifests(files, folder):
    manifests = {}
    for path, info in files.items():
        root, _, filename = path.partition("/")
        if root != folder or "/" in filename:
            continue
        # A literal package-as such as Atlas_Classic is also a valid base name.
        name = folder if filename == folder + ".toc" else toc_folder(filename)
        if not name or name.casefold() != folder.casefold():
            continue
        if name != folder:
            raise ValueError(f"Check addon name casing in {path}")
        # BigWigs recognizes both Atlas_Camelot.toc and Atlas-Camelot.toc.
        flavor = filename[len(folder) + 1:-4].casefold()
        if flavor in manifests:
            raise ValueError(f"Ambiguous TOCs: {manifests[flavor].filename} and {path}")
        manifests[flavor] = info
    if not manifests:
        raise ValueError(f"Missing packaged TOC for {folder}")
    return manifests.values()


def _read_manifest(archive, info):
    if info.file_size > _MAX_TEXT:
        raise ValueError(f"Oversized TOC {info.filename}")
    text = archive.read(info).decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError(f"NUL in TOC {info.filename}")
    # Accept both single-client and universal TOCs, without pinning a patch number.
    if not re.search(r"^[ \t]*##[ \t]*Interface:[ \t]*[1-9][0-9]*(?=[, \t\r]|$)", text, re.IGNORECASE | re.MULTILINE):
        raise ValueError(f"{info.filename} needs a numeric Interface in the packaged TOC")
    return text


def _check_manifest(archive, info, provider, version):
    entries, versions = [], []
    # BigWigs writes LF or CRLF. splitlines() also treats Unicode separators
    # inside comments as new TOC entries.
    for raw in _read_manifest(archive, info).split("\n"):
        line = raw.strip(" \t\r")
        if match := re.fullmatch(r"##\s*Version:\s*(.*)", line, re.IGNORECASE):
            versions.append(match[1])
        elif line and not line.startswith("#"):
            entry = line.replace("\\", "/")
            # Conditional or aliased entries must not hide a second load.
            target = posixpath.normpath(entry.partition("[")[0].strip())
            if target.casefold() == provider.casefold():
                entries.append(entry)
    if versions != [version]:
        raise ValueError(f"{info.filename} must declare exactly one Version matching {version}")
    if entries != [provider]:
        raise ValueError(f"{info.filename} must list {provider} exactly once, unconditionally")


def _check_zip(path, folder, relative_provider, data, version, required_folders):
    if path.is_symlink() or not path.is_file() or not str(path).isprintable():
        raise ValueError("Expected a regular ZIP file")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        with zipfile.ZipFile(stream) as archive:
            files = _members(archive)
            entry = folder + "/" + relative_provider
            if entry not in files:
                raise ValueError(f"Missing {entry}. Check Git tracking and .pkgmeta ignore rules.")
            if files[entry].file_size != len(data) or archive.read(entry) != data:
                raise ValueError(f"ZIP differs from the checked file {entry}. Check .pkgmeta plain-copy.")
            for info in _manifests(files, folder):
                _check_manifest(archive, info, relative_provider, version)
            for other in required_folders:
                for info in _manifests(files, other):
                    _read_manifest(archive, info)
        stream.seek(0)
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_archives(pattern, folder, relative_provider, expected_provider, expected_version,
                    locales=("enUS",), required_folders=()):
    """Validate trusted checkout Lua once per language. Never execute or extract ZIP code."""
    # A hook passes exact filenames, which may contain literal brackets.
    exact = "[" in str(pattern) and "*" not in str(pattern) and "?" not in str(pattern)
    paths = [str(pattern)] if exact and Path(pattern).is_file() else sorted(glob.glob(str(pattern)))
    if not paths:
        raise ValueError(f"No ZIP matched {pattern}")
    _check_path(relative_provider)
    provider = Path(expected_provider)
    if provider.is_symlink() or not provider.is_file() or provider.stat().st_size > _MAX_TEXT:
        raise ValueError(f"Expected a trusted provider of at most 8 MiB at {provider}")
    data = provider.read_bytes()
    version = expected_version
    installed_id = None
    for locale in dict.fromkeys(locales) or ("enUS",):
        latest = validate_file(provider, folder, locale, snapshot=True)["rows"][-1]
        if version is None:
            version = latest["version"]
        if latest["version"] != version or not version or "@project-version@" in version:
            raise ValueError(f"{locale} · provider currentVersion differs from expected version {version}")
        if installed_id is not None and latest["id"] != installed_id:
            raise ValueError(f"{locale} · currentReleaseId differs between locales")
        installed_id = latest["id"]

    # A NoLib build rewrites the staged TOCs after the main ZIP is created.
    # Inspect each archive's own manifests, including when there is no fallback TOC.
    digests = {}
    required = tuple(required_folders)
    for path in paths:
        try:
            digests[path] = _check_zip(Path(path), folder, relative_provider, data, version, required)
        except (ValueError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error) as error:
            raise ValueError(f"{path} · {error}") from error
    for path, digest in digests.items():
        print(f"OK · {folder} · {version} · {path} · sha256:{digest}")
    return digests
