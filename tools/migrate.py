"""Export a trusted standalone provider into a new, reviewable project overlay."""

import json
import re
import shlex
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import generate
from history import Store, key, merge, seed, write_atomic

CLIENTS = "enUS enGB deDE esES esMX frFR itIT koKR ptBR ptPT ruRU zhCN zhTW".split()
CATEGORIES = {"new": "Added", "improved": "Changed", "fixed": "Fixed", "important": "Important"}
PROVIDER = "GazetteProvider.lua"


def arguments(commands):
    parser = commands.add_parser("migrate", help="export a trusted standalone legacy provider")
    parser.add_argument(
        "--provider", type=Path, help="auto-detect next to the TOC or in one addon folder"
    )
    parser.add_argument("--toc", type=Path)
    parser.add_argument("--name", help="technical addon folder name")
    parser.add_argument("--content-locale", default="enUS")
    parser.add_argument(
        "--migration-locale", action="append", default=[], help="probe an additional locale"
    )
    parser.add_argument("--locale-alias", action="append", default=[], metavar="CLIENT=LANGUAGE")
    parser.add_argument("--migration-dir", type=Path, default=Path("gazette-migration"))
    parser.add_argument(
        "--confirm-migration",
        action="store_true",
        help="allow executing the detected trusted provider",
    )
    parser.add_argument("--github-output", type=Path)


def discover(args):
    provider = args.provider
    if not provider and args.toc:
        provider = args.toc.with_name(PROVIDER)
    if not provider:
        paths = [Path(PROVIDER), *Path.cwd().glob("*/" + PROVIDER)]
        found = [p for p in paths if p.is_file() and not p.parent.name.startswith(".")]
        if len(found) != 1:
            raise ValueError(
                "Expected one GazetteProvider.lua. Select it with --toc or --provider."
            )
        provider = found[0]
    if provider.is_symlink() or provider.parent.is_symlink() or not provider.is_file():
        raise ValueError("Expected a regular standalone provider file")
    if not args.confirm_migration:
        raise ValueError(
            f"Found {provider}. No Lua executed. Review it and pass --confirm-migration for trusted code."
        )
    toc = args.toc
    if not toc:
        files = list(provider.parent.glob("*.toc"))
        if len(files) == 1:
            toc = files[0]
    name = args.name or (toc.stem if toc else None)
    if not name or not re.fullmatch(r"!*[A-Za-z0-9_][A-Za-z0-9_-]{0,127}", name):
        raise ValueError("Supply --toc or --name with the exact addon name.")
    return provider, toc, name


def discover_languages(args, provider, name):
    fallback = args.content_locale
    clients = sorted(set([fallback, *CLIENTS, *args.migration_locale]))
    if not all(generate.LOCALE.fullmatch(language) for language in clients):
        raise ValueError("Invalid migration locale. Use enUS, deDE or another WoW locale.")
    snapshots = {
        lang: generate.validate_file(provider, name, lang, snapshot=True) for lang in clients
    }
    base = snapshots[fallback]
    if base["profile"].get("locale", fallback) != fallback:
        raise ValueError("Select the provider's default language with --content-locale.")
    translations = {fallback: base}
    redirects = {}
    for client, snapshot in snapshots.items():
        if client == fallback or snapshot == base:
            continue
        target = snapshot["profile"].get("locale", client)
        if target == client:
            translations[client] = snapshot
        elif snapshots.get(target) == snapshot:
            redirects[client] = target
        else:
            raise ValueError(
                f"Ambiguous {client} translation. Check the profile and --migration-locale {target}."
            )
    specs = list(args.locale_alias)
    for client, target in redirects.items():
        if f"{client}={target}" not in specs:
            specs.append(f"{client}={target}")
    aliases = generate.locale_aliases(specs, translations, fallback)
    return translations, aliases


def markdown(snapshot):
    """Provide an editable index. The ledger retains the exact validated Lua records."""
    lines = [
        "# Changelog",
        "",
        "<!-- Migrated releases use their published snapshots. Add new versions above them. -->",
    ]
    for row in reversed(snapshot["rows"]):
        version = row["version"]
        if not re.fullmatch(r"[^\s\[\]]+", version):
            raise ValueError(f"Cannot represent version {version!r} as a Markdown heading")
        heading = f"## [{version}]"
        if row.get("date"):
            try:
                heading += " - " + date.fromisoformat(row["date"]).isoformat()
            except ValueError:
                pass  # The original free-form date is still in the snapshot.
        lines.extend(["", heading])
        if "headline" in row:
            lines.append("headline: " + row["headline"])
        if "changes" in row:
            previous = None
            for change in row["changes"]:
                if previous != change["type"]:
                    previous = change["type"]
                    lines.extend(["", "### " + CATEGORIES[previous]])
                lines.append("- " + change["text"])
        else:
            content = row.get("lines") or [block["text"] for block in row.get("blocks", [])]
            if "markdown" in row:
                content = [
                    re.sub(r"^(?:•|\d+\.) +", "", line)
                    for line in snapshot["rendered"][str(row["id"])]
                ]
            lines.extend("- " + line for line in content)
    return "\n".join(lines) + "\n"


def workflow(name, fallback, translations, aliases):
    options = dict(
        addon=name,
        source="changelog",
        changelog="CHANGELOG.md",
        locale=fallback,
        migrated=True,
        translations=translations,
        aliases=aliases,
    )
    job = subprocess.run(
        ["node", generate.ROOT / "site/workflow.js"],
        input=json.dumps(options).encode(),
        timeout=10,
        capture_output=True,
        check=False,
    )
    if job.returncode:
        raise ValueError(
            job.stderr.decode(errors="replace").strip() or "Workflow generation failed"
        )
    return job.stdout


def migrate(args, check_toc):
    provider, toc, name = discover(args)
    destination = args.migration_dir
    if destination.exists() or destination.is_symlink():
        raise ValueError("Migration directory already exists. Choose a new --migration-dir.")
    version = check_toc(toc, provider) if toc else None
    translations, aliases = discover_languages(args, provider, name)
    fallback = args.content_locale
    state = dict(
        schema=1,
        addon=name,
        strategy="sequence",
        fallback=fallback,
        languages=sorted(translations),
        entries=[],
        profiles={},
    )
    seed(state, translations)
    current = state["entries"][-1]
    if version and version not in ("@project-version@", current["version"]):
        raise ValueError("TOC version differs from the installed provider version")
    sources = {}
    paths = {}
    for lang, snapshot in translations.items():
        path = "CHANGELOG.md" if lang == fallback else f"CHANGELOG.{lang}.md"
        paths[lang] = path
        sources[lang] = dict(file=path, numeric=False, source=markdown(snapshot))
    parsed = dict(zip(sources, generate.parse(list(sources.values())), strict=True))
    for rows in parsed.values():
        if [r["version"] for r in rows] != [key(e["version"]) for e in reversed(state["entries"])]:
            raise ValueError("Markdown conversion would change published versions")
    rows = merge(state, parsed, key(current["version"]), current["version"], capture_legacy=True)
    data = generate.render(rows, state, aliases)
    ledger = f".gazette/{name}.json"
    extra = {lang: path for lang, path in paths.items() if lang != fallback}
    yaml = workflow(name, fallback, extra, aliases)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "project"
        candidate = stage / name / PROVIDER
        write_atomic(candidate, data)
        for lang in translations:
            generate.validate_file(candidate, name, lang, previous=provider)
        for client in aliases:
            generate.validate_file(candidate, name, client)
        for spec in sources.values():
            write_atomic(stage / spec["file"], spec["source"].encode())
        Store(stage / ledger, None).commit(state)
        write_atomic(stage / ".github/workflows/provider-generate.yml", yaml)
        if destination.exists() or destination.is_symlink():
            raise ValueError("Migration directory appeared during export")
        stage.rename(destination)
    print(f"OK · {name} · {len(rows)} release(s) · {', '.join(paths)} · {destination}")
    command = [
        "gazette",
        "generate",
        "--toc",
        f"{name}/{name}.toc",
        "--id-strategy",
        "sequence",
        "--state",
        ledger,
        "--content-locale",
        fallback,
    ]
    for lang, path in extra.items():
        command.extend(["--translation", f"{lang}={path}"])
    for client, target in sorted(aliases.items()):
        command.extend(["--locale-alias", f"{client}={target}"])
    print("Review the export before merging it into the repository. For subsequent releases run")
    print(shlex.join(command))
    if args.github_output:
        generate.export_fields(
            args.github_output, destination / name / PROVIDER, current, len(rows), destination
        )
