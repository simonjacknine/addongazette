"""Generate self-contained API v1.1 providers in an addon's staging directory."""

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import sources
    from .build import ROOT, adapter
    from .history import Store, canonical_types, key, merge, retain, seed, write_atomic
    from .registration import repository_visibility
else:
    import sources
    from build import ROOT, adapter
    from history import Store, canonical_types, key, merge, retain, seed, write_atomic
    from registration import repository_visibility

TOOLS = ROOT / "tools"
MARKER = b"-- Addon Gazette generated provider v1.1 / SHA256 "
LOCALE = re.compile("[a-z]{2}[A-Z]{2}")
REGIONS = (("esES", "esMX"), ("ptBR", "ptPT"), ("enUS", "enGB"))


def locale_aliases(specs, languages, fallback):
    """Resolve client locales only. Aliases never add a translation to the ledger."""
    aliases = {}
    for spec in specs:
        client, _, language = spec.strip().partition("=")
        if not LOCALE.fullmatch(client) or language not in languages:
            raise ValueError(
                f"Expected a locale alias such as esMX=esES targeting a supplied language: {spec}"
            )
        if client in languages or client in aliases:
            raise ValueError(f"Duplicate locale or alias {client}. Never shadow a translation.")
        aliases[client] = language
    for pair in REGIONS:
        for language, client in (pair, pair[::-1]):
            if (
                language in languages
                and language != fallback
                and client not in languages
                and client not in aliases
            ):
                print(
                    f"WARNING · {client} will use {fallback}. Consider --locale-alias {client}={language}.",
                    file=sys.stderr,
                )
    return aliases


def packaging_arguments(parser):
    parser.add_argument("--packager", choices=["bigwigs"], help="prepare a BigWigs checkout")
    parser.add_argument("--pkgmeta", type=Path, help="custom metadata path used by release.sh -m")
    parser.add_argument("--no-optional-dependency", action="store_true",
                        help="leave existing CurseForge relations unchanged")


def arguments(commands):
    for mode in ("generate", "preview"):
        parser = commands.add_parser(mode, help=f"{mode} an API v1.1 provider from release notes")
        sources.arguments(parser)
        packaging_arguments(parser)
        parser.add_argument("--format-check", choices=("off", "warn", "strict"), default="off",
                            help="import flexibly (off), report Keep a Changelog warnings (warn), "
                                 "or fail on them (strict)")
        parser.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
        parser.add_argument("--tag", help="target tag, defaults to TOC version or newest entry")
        parser.add_argument("--toc", type=Path, help="packaged TOC with its final version")
        parser.add_argument(
            "--output", "--provider", type=Path, help="default GazetteProvider.lua beside TOC"
        )
        parser.add_argument("--name", help="technical addon folder name, defaults to TOC stem")
        parser.add_argument("--content-locale", default="enUS")
        parser.add_argument("--previous", type=Path, help="trusted previously published provider")
        parser.add_argument("--id-strategy", choices=["numeric", "sequence"], default="numeric")
        parser.add_argument("--translation", action="append", default=[], metavar="LOCALE=FILE")
        parser.add_argument(
            "--locale-alias", action="append", default=[], metavar="CLIENT=LANGUAGE"
        )
        parser.add_argument(
            "--history-limit", default="auto", help="auto, all or a cap from 1 to 256"
        )
        storage = parser.add_mutually_exclusive_group()
        storage.add_argument(
            "--state", type=Path, help="persistent release ledger outside the addon"
        )
        storage.add_argument("--state-branch", help="dedicated branch gazette-state/NAME on origin")
        parser.add_argument(
            "--init-state",
            action="store_true",
            help="start a new ledger, optionally from --previous",
        )
        parser.add_argument("--dry-run", action="store_true", default=mode == "preview")
        parser.add_argument(
            "--github-output", type=Path, help="write safe summary fields for Actions"
        )
    parser = commands.add_parser("release-notes", help="extract one tagged release as GitHub Markdown")
    parser.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
    parser.add_argument("--tag", required=True)
    parser.add_argument("--tag-suffix")
    parser.add_argument("--output", type=Path, help="new Markdown file, defaults to stdout")
    parser = commands.add_parser("lint", help="check Keep a Changelog formatting without building a provider")
    parser.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
    parser.add_argument("--strict", action="store_true", help="fail on format warnings")
    parser.add_argument("--id-strategy", choices=("numeric", "sequence"), default="numeric")
    parser.add_argument("--tag-suffix")
    parser = commands.add_parser("verify-zip", help="check the provider in the final game ZIP")
    packaging_arguments(parser)
    parser.add_argument("archive", type=Path, help="ZIP path or a quoted BigWigs ZIP glob")
    parser.add_argument("--toc", type=Path)
    parser.add_argument("--tag", help="expected BigWigs tag for @project-version@")
    parser.add_argument("--github-output", type=Path, help="write the verified archive digests")
    parser.add_argument("--require-folder", action="append", default=[], help="required extra addon in each ZIP")
    parser.add_argument("--locale", action="append", help="client locale for BigWigs validation")
    parser.add_argument("--provider", type=Path)
    parser.add_argument("--name")


def parse(requests, *, private=False):
    # The browser and the CLI share the exact same Markdown and version rules.
    try:
        job = subprocess.run(
            ["node", ROOT / "site/changelog.js"],
            timeout=20,
            input=json.dumps(requests).encode(),
            capture_output=True,
        )
    except FileNotFoundError as exc:
        raise ValueError("Install Node.js 20+ for generation") from exc
    if private and job.returncode:
        raise ValueError("Check the draft Markdown locally. Parser details withheld.")
    if job.returncode:
        raise ValueError(
            job.stderr.decode(errors="replace").strip() or "Markdown conversion failed"
        )
    if not private:
        for line in job.stderr.decode(errors="replace").splitlines():
            print(f"WARNING · {line[:512]}", file=sys.stderr)
    return json.loads(job.stdout)


def literal(value, indent=0):
    """Emit Lua 5.1 data. No input is interpolated as an identifier or executable expression."""
    if isinstance(value, str):
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value):
            raise ValueError("invalid control character")
        return json.dumps(value, ensure_ascii=False)
    if type(value) in (int, bool):
        return json.dumps(value)
    if isinstance(value, list):
        items = [literal(v, indent + 1) for v in value]
    elif isinstance(value, dict):
        items = [f"[{literal(k)}] = {literal(v, indent + 1)}" for k, v in sorted(value.items())]
    else:
        raise ValueError("unsupported provider value")
    padding = "    " * indent
    return "{\n" + "".join(padding + "    " + item + ",\n" for item in items) + padding + "}"


def render(rows, state, aliases=None):
    fallback = state["fallback"]
    localized = len(state["languages"]) > 1
    chunks = []
    if localized:
        chunks.append("local language = GetLocale()")
        for client, target in sorted((aliases or {}).items()):
            chunks.append(f"if language == {literal(client)} then language = {literal(target)} end")
        chunks.append("local profile, releases")
        branch = "if"
    for locale in sorted(state["languages"], key=lambda lang: lang == fallback):
        profile = dict(state["profiles"].get(locale, {"locale": locale}))
        releases = [
            dict(canonical_types(e["notes"][locale]), id=e["id"], version=e["version"]) for e in rows
        ]
        if localized:
            if locale == fallback:
                chunks.append("else")
            else:
                chunks.append(f"{branch} language == {literal(locale)} then")
                branch = "elseif"
            profile.update(locale=locale, refreshLocale=True)
        prefix = "    " if localized else "local "
        chunks.append(prefix + "profile = " + literal(profile, int(localized)))
        chunks.append(prefix + "releases = " + literal(releases, int(localized)))
    if localized:
        chunks.append("end")
    # Send the status to existing archives even when the history limit omits
    # the corresponding text. The adapter adds IDs for the bundled rows.
    earlier = [e["id"] for e in state["entries"]
               if e["id"] < rows[0]["id"] and e["notes"][fallback].get("yanked")]
    if len(earlier) + sum(bool(e["notes"][fallback].get("yanked")) for e in rows) > 256:
        raise ValueError("More than 256 withdrawals in the selected history")
    footer = adapter().replace("--[[trimmed withdrawals]]", ", ".join(map(str, earlier)))
    body = ("\n".join(chunks) + "\n\n" + footer).encode()
    return MARKER + hashlib.sha256(body).hexdigest().encode() + b"\n" + body


def original(path):
    if path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink {path}")
    if not path.exists():
        return None
    data = path.read_bytes()
    marker, _, body = data.partition(b"\n")
    digest = hashlib.sha256(body).hexdigest().encode()
    if marker not in (MARKER + digest, b"-- Addon Gazette generated provider v1 / SHA256 " + digest):
        raise ValueError(
            f"Refusing to overwrite a handwritten or edited provider: {path}. "
            "Check your source, then use gazette migrate for a trusted legacy file."
        )
    return data


def validate_file(path, name, locale, previous=None, trim=False, snapshot=False, *, private=False):
    cmd = [
        sys.executable,
        "-I",
        "-X", f"utf8={sys.flags.utf8_mode}",
        TOOLS / "gazette",
        "--worker",
        "validate",
        path,
        "--name",
        name,
        "--locale",
        locale,
    ]
    if previous:
        cmd.extend(["--previous", previous])
    if trim:
        cmd.append("--allow-trim")
    if snapshot:
        cmd.append("--snapshot")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    if result.returncode:
        if private:
            raise ValueError(f"{locale} · Draft provider validation failed. Details withheld.")
        raise ValueError(f"{locale} · {result.stderr.strip() or 'validation failed'}")

    if snapshot:
        return json.loads(result.stdout)


def verify_zip(args, check_toc):
    provider = args.provider or args.toc.with_name("GazetteProvider.lua")
    if not check_toc(args.toc, provider):
        raise ValueError("Missing final TOC version")
    folder = args.name or args.toc.stem
    with zipfile.ZipFile(args.archive) as archive:
        for path in (args.toc, provider):
            entry = folder + "/" + path.resolve().relative_to(args.toc.resolve().parent).as_posix()
            if archive.namelist().count(entry) != 1:
                raise ValueError(f"ZIP must contain {entry} exactly once")
            if (
                archive.getinfo(entry).file_size != path.stat().st_size
                or archive.read(entry) != path.read_bytes()
            ):
                raise ValueError(f"ZIP differs from the checked file {entry}")
    print("OK · ZIP matches the staged TOC and provider")


def export_fields(path, provider, current, count, migration=None, *, draft=None):
    fields = {
        "release-id": current["id"],
        "version": current["version"],
        "release-count": count,
        "provider-path": str(provider),
    }
    if migration:
        fields["migration-dir"] = str(migration)
    if draft is not None:
        fields["draft"] = "true" if draft else "false"
    if any(re.search(r"[\r\n]", str(v)) for v in fields.values()):
        raise ValueError("Cannot export multiline action outputs")
    with path.open("a", encoding="utf-8") as handle:
        for field, value in fields.items():
            print(f"{field}={value}", file=handle)


def generate(args, read_source, check_toc):
    output = args.output or (args.toc.parent if args.toc else Path.cwd()) / "GazetteProvider.lua"
    if not LOCALE.fullmatch(args.content_locale):
        raise ValueError("Use a content locale such as enUS or deDE")
    name = args.name or (args.toc.stem if args.toc else "MyAddon")
    if not re.fullmatch(r"!*[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid addon name")
    toc_version = check_toc(args.toc, output) if args.toc else None
    if args.toc and not toc_version:
        raise ValueError("Missing final TOC version")
    target = sources.target_version(args.tag or toc_version, args.tag_suffix)
    if toc_version and key(toc_version) != target:
        raise ValueError("TOC version differs from target tag")
    if args.id_strategy == "sequence" and not (args.state or args.state_branch):
        raise ValueError("The sequence strategy requires --state or --state-branch")
    if args.init_state and not (args.state or args.state_branch):
        raise ValueError("--init-state requires --state or --state-branch")
    if args.state and (
        args.state.resolve() == output.resolve() or args.state.suffix.lower() != ".json"
    ):
        raise ValueError("State must be a separate .json file")
    old = original(output) if not args.dry_run else None
    files = {args.content_locale: args.changelog}
    for spec in args.translation:
        lang, sep, path = spec.partition("=")
        if not LOCALE.fullmatch(lang) or not sep or not path or lang in files:
            raise ValueError("Use unique translations such as --translation deDE=CHANGELOG.de.md")
        files[lang] = Path(path)
    aliases = locale_aliases(args.locale_alias, files, args.content_locale)
    identity = dict(
        schema=1,
        addon=name,
        strategy=args.id_strategy,
        fallback=args.content_locale,
        languages=sorted(files),
    )
    if args.format_check != "off" and args.source != "changelog":
        raise ValueError("--format-check requires --source changelog")
    requests, draft = sources.requests(args, files, args.tag or toc_version, target, read_source)
    if draft:
        action = args.github_output or os.environ.get("GITHUB_ACTIONS") == "true"
        if not args.dry_run and action and repository_visibility(os.environ) != "private":
            raise ValueError("Generate unpublished drafts locally or in a private repository. Use preview here.")
        print("WARNING · Using unpublished draft notes. IDs are provisional. The ledger stays unchanged.",
              file=sys.stderr)
    store = Store(args.state, args.state_branch) if args.state or args.state_branch else None
    state = (
        store.load(identity, args.init_state) if store else dict(identity, entries=[], profiles={})
    )
    if args.init_state and args.previous:
        seed(
            state,
            {lang: validate_file(args.previous, name, lang, snapshot=True, private=draft) for lang in files},
        )
    for request in requests:
        request["check"] = args.format_check
    languages = dict(zip(files, parse(requests, private=draft), strict=True))
    selected = merge(state, languages, target, toc_version, capture_legacy=args.init_state)
    rows = retain(selected, args.history_limit)
    current = rows[-1]
    data = render(rows, state, aliases)
    if len(data) > 8 * 1024 * 1024:
        raise ValueError("Generated provider exceeds 8 MiB. Reduce --history-limit.")
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / "GazetteProvider.lua"
        candidate.write_bytes(data)
        for lang in files:
            validate_file(
                candidate,
                name,
                lang,
                args.previous or (output if old else None),
                len(rows) < len(selected),
                private=draft,
            )
        # A newly redirected client may previously have received the fallback.
        # Compare published history on the content languages above.
        for client in aliases:
            validate_file(candidate, name, client, private=draft)
    if args.dry_run:
        if not args.github_output and not draft:
            sys.stdout.buffer.write(data)
    else:
        if original(output) != old:
            raise ValueError("Concurrent provider update, retry the build")
        # Published builds reuse this history. A draft must never seed a later release.
        if store and not draft:
            store.commit(state)
        if data != old or draft:
            write_atomic(output, data, private=draft)
    label = "preview" if args.dry_run else "generated"
    print(
        f"OK · {label} · {name} · {len(rows)} release(s) · installed ID {current['id']} · {current['version']}",
        file=sys.stderr,
    )
    if args.github_output:
        export_fields(args.github_output, "" if args.dry_run else output, current, len(rows), draft=draft)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                print(
                    f"### Gazette {label} · {name} · {len(rows)} release(s) · ID {current['id']}",
                    file=summary,
                )
                if draft:
                    print("Unpublished draft validated. Content withheld. Release ID is provisional.", file=summary)
                elif args.dry_run:
                    excerpt = data.decode()[:16000]
                    print("<pre>" + html.escape(excerpt) + "</pre>", file=summary)
                    if len(data.decode()) > len(excerpt):
                        print(
                            "Showing the first 16,000 characters. Run gazette preview locally for all notes.",
                            file=summary,
                        )
    return draft
