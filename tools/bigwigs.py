"""Prepare the caller's checkout for BigWigs without changing source TOCs or committing."""
import json
import os
import re
import sys
from pathlib import Path

if __package__:
    from . import generate
    from .bigwigs_zip import toc_folder, verify_archives
    from .history import git, key, write_atomic
    from .pkgmeta import PkgMeta
else:
    import generate
    from bigwigs_zip import toc_folder, verify_archives
    from history import git, key, write_atomic
    from pkgmeta import PkgMeta

TOKEN = "@project-version@"


def local_path(path):
    """Only allow ordinary files beneath this checkout. Reject symlinked parents too."""
    root = Path.cwd()
    path = path.absolute().relative_to(root)
    if (not path.parts or any(p.startswith(".") for p in path.parts)
            or path.resolve() != root / path or path.is_symlink()):
        raise ValueError(f"Expected a visible project file without symlinks: {path}")
    return path


def tracked(path):
    return bool(git("--literal-pathspecs", "ls-files", "-z", "--", str(path)))


def manifests(parent, name):
    return sorted(p for p in parent.glob("*.toc")
                  if p.stem == name or toc_folder(p.name) == name)


def discover(args, meta):
    """Find the source folder BigWigs will move into the installed addon folder."""
    hint = args.name or meta.package
    if hint and not re.fullmatch(r"!*[A-Za-z0-9_-]+", hint):
        raise ValueError("Invalid BigWigs addon name")
    if args.toc:
        toc = local_path(args.toc)
        name = args.name or (meta.package if toc.stem == meta.package else toc_folder(toc.name))
        parent = toc.parent
    else:
        if not hint:
            names = {toc_folder(p.name) for p in Path.cwd().glob("*.toc")}
            if len(names) != 1 or None in names:
                raise ValueError("Specify --toc and --name, or set package-as in .pkgmeta")
            hint = names.pop()
        name = hint
        parent = Path(".")
        if not manifests(parent, name):
            parents = [Path(src).relative_to(meta.package or name) for src, dst in meta.moves.items()
                       if dst == name and src.startswith((meta.package or name) + "/")]
            if len(parents) != 1:
                raise ValueError(f"Cannot locate {name}.toc. Check package-as and move-folders or supply --toc")
            parent = parents[0]
    if not name or len(name) > 128:
        raise ValueError("Invalid BigWigs addon name")
    if parent == Path("."):
        if meta.package and meta.package != name:
            raise ValueError(f"{name} must match package-as: {meta.package} for a root provider")
    else:
        source = f"{meta.package or name}/{parent.as_posix()}"
        if meta.moves.get(source) != name:
            raise ValueError(f"Missing move-folders entry for the installed addon: {source}: {name}")
    tocs = [local_path(p) for p in manifests(parent, name) if not meta.ignored(p.as_posix())]
    if not tocs or args.toc and toc not in tocs:
        raise ValueError(f"No matching TOC for {name}. Check spelling and .pkgmeta ignore")
    if args.toc:
        tocs.remove(toc)
        tocs.insert(0, toc)
    return name, tocs


def filter_lines(lines, keyword, active=False):
    """Apply one BigWigs TOC filter, in the same order as release.sh."""
    excluded = "non-" + keyword if active else keyword
    kept = keyword if active else "non-" + keyword
    skip, uncomment = False, False
    for line in lines:
        if f"#@{excluded}@" in line:
            skip = True
        elif f"#@end-{excluded}@" in line:
            skip = False
        elif skip:
            continue
        elif keyword != "do-not-package" and f"#@{kept}@" in line:
            uncomment = not active
        elif keyword != "do-not-package" and f"#@end-{kept}@" in line:
            uncomment = False
        else:
            yield re.sub(r"^#[ \t]+", "", line) if uncomment else line


def release_lines(text, tag):
    """Resolve the build type and release tag without rewriting source manifests."""
    lines = filter_lines(text.splitlines(), "do-not-package")
    lines = filter_lines(lines, "debug")
    for line in filter_lines(lines, "alpha", active=not tag or "alpha" in tag.lower()):
        yield line.replace(TOKEN, tag or TOKEN)


def resolved_version(tocs, provider, tag, meta, read_source, check_toc):
    versions = set()
    for path in tocs:
        text = read_source(path)
        if TOKEN in text and meta.plain_copy(path.as_posix()):
            raise ValueError(f"plain-copy prevents BigWigs from expanding {TOKEN} in {path}")
        try:
            version = check_toc(path, provider, release_lines(text, tag))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if not version or TOKEN in version:
            raise ValueError(f"{path}: set a final Version or supply the release tag for {TOKEN}")
        versions.add(version)
    if len(versions) != 1:
        raise ValueError("BigWigs TOCs declare different versions. Build each version separately.")
    version = versions.pop()
    # A stale provider and stale fixed TOC can agree with each other on a new tag.
    # Custom tag schemes (including suffixes) can intentionally differ.
    if (re.fullmatch(r"\d+(?:\.\d+)+", key(tag))
            and re.fullmatch(r"\d+(?:\.\d+)+", key(version))
            and key(tag) != key(version)):
        raise ValueError(f"TOC version {version} differs from release tag {tag}")
    return version


def modules(meta, name):
    for src, dst in meta.moves.items():
        if "/" in dst or dst == name:
            continue
        path = Path(src).parts
        if path[0] == (meta.package or name) and manifests(Path(*path[1:]), dst):
            yield dst


def run(args, read_source, check_toc, validate):
    meta = PkgMeta(Path.cwd(), args.pkgmeta)
    name, tocs = discover(args, meta)
    args.name, args.toc = name, tocs[0]
    generating = args.command in ("generate", "preview")
    dry = generating and args.dry_run
    checking = args.command == "verify-zip"
    chosen = args.output if generating else args.provider
    provider = local_path(chosen or args.toc.with_name("GazetteProvider.lua"))
    if provider.suffix != ".lua":
        raise ValueError("Expected a Lua provider")
    if meta.path == provider.absolute() or meta.path in (toc.absolute() for toc in tocs):
        raise ValueError("Use a separate .pkgmeta file")
    if generating and args.state and args.state.absolute() == meta.path:
        raise ValueError("Use a separate ledger file")
    relative = provider.relative_to(args.toc.parent).as_posix()
    tag = args.tag
    if not checking and not dry:
        if git("rev-parse", "--show-prefix").strip():
            raise ValueError("Run BigWigs preparation from the Git checkout root")
        for path in tocs:
            if not tracked(path):
                raise ValueError(f"BigWigs skips untracked TOC {path}. Add it to Git first.")
        if args.command == "validate" and not tracked(provider):
            raise ValueError(f"BigWigs skips untracked {provider}. Add your provider to Git first.")
    if not (checking or dry) or (not tag and Path(".git").exists()):
        tags = git("tag", "--points-at", "HEAD").decode().splitlines()
        if not tag and len(tags) == 1:
            tag = args.tag = tags[0]
        if not (checking or dry):
            if tag and tag not in tags:
                raise ValueError("Check out the exact BigWigs release tag and fetch the tags first")
            if len(tags) > 1 and (not tag or os.getenv("GITHUB_REF") != "refs/tags/" + tag
                                  or os.getenv("GITHUB_REF_NAME") != tag):
                raise ValueError("Multiple tags at HEAD. Run the workflow from the intended tag.")
    version = resolved_version(tocs, provider, tag, meta, read_source, check_toc)
    if checking:
        required = set(args.require_folder).union(modules(meta, name))
        digests = verify_archives(str(args.archive), name, relative, provider, version,
                                  args.locale or ["enUS"], sorted(required))
        if args.github_output:
            with args.github_output.open("a", encoding="utf-8") as file:
                print("archive-digests=" + json.dumps(digests), file=file)
        return

    # Prepare the metadata edit before writing a ledger, provider or index entry.
    dependency = not args.no_optional_dependency and name.casefold() != "addongazette"
    # The packager infers the shortest root TOC and aborts on a flavor suffix.
    # Make the selected name explicit whenever that inference is unsafe.
    root_tocs = list(Path.cwd().glob("*.toc"))
    fallback = name + ".toc"
    inferable = (toc_folder(fallback) == name and any(p.name == fallback for p in root_tocs)
                 and all(p.name == fallback or len(p.name) > len(fallback) for p in root_tocs))
    text = meta.update(provider.as_posix(), dependency, package=None if inferable else name)
    if generating:
        args.output = provider
        if args.state_branch == "auto":
            args.state_branch = "gazette-state/" + name
        if args.tag_suffix and version.endswith(args.tag_suffix):
            raise ValueError("BigWigs keeps the tag suffix. Use sequence IDs or a fixed numeric TOC version.")
        if args.id_strategy == "numeric" and not re.fullmatch(r"\d+\.\d+\.\d+", key(version)):
            raise ValueError("Use --id-strategy sequence with --state or --state-branch for non-X.Y.Z tags")
        draft = generate.generate(args, read_source, lambda *_: version)
    else:
        args.provider = provider
        result = validate(args, lambda *_: version)
        print("OK · " + result)
    if dry:
        return
    if generating and not tracked(provider):
        # BigWigs excludes untracked files. Intent-to-add lets the packager
        # read the working copy without staging unpublished notes.
        flags = ["--intent-to-add"] if draft else []
        git("--literal-pathspecs", "add", "-f", *flags, "--", str(provider))
        message = "marked intent to add" if draft else "added"
        print(f"BigWigs · {message} {provider} in the local Git index", file=sys.stderr)
    if text != meta.text:
        write_atomic(meta.path, text.encode())
    relation = "optional addon-gazette" if dependency else "relations unchanged"
    print(f"BigWigs · {name} · {version} · {meta.path.name} · {relation}", file=sys.stderr)
