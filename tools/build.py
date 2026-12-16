"""Build reproducible addon and example archives using only the standard library."""
import argparse
import json
import os
import re
import zipfile
from pathlib import Path

if __package__:
    from .clients import CLIENTS, check_interfaces
else:
    from clients import CLIENTS, check_interfaces

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
MARKER = "-- Addon Gazette API v1.1."
LICENSE = (ROOT / "LICENSE").read_text().strip()


def adapter():
    source = (EXAMPLES / "Basic/GazetteProvider.lua").read_text()
    shared = source.split(MARKER, 1)[1].split("--[[\nMIT License", 1)[0].rstrip()
    return MARKER + shared + "\n\n--[[\n" + LICENSE + "\n]]\n"


def example_files(sync=False):
    footer = adapter()
    for path in sorted(EXAMPLES.glob("*/GazetteProvider.lua")):
        name = path.parent.name
        code = path.read_text()
        expected = code.split(MARKER, 1)[0].rstrip() + "\n\n" + footer
        if code != expected:
            if not sync:
                raise ValueError(f"{path} has a stale adapter. Run tools/build.py --sync")
            path.write_text(expected)
        folder = "GazetteExample" + name
        toc = path.with_name(name + ".toc")
        check_interfaces(toc.read_text(encoding="utf-8-sig").splitlines(), toc.name)
        yield f"{folder}/{folder}.toc", toc.read_bytes()
        yield f"{folder}/GazetteProvider.lua", expected.encode()


def fixture_files():
    interfaces = ", ".join(client.interface for client in CLIENTS)
    lua = (ROOT / "tests/provider_fixture.lua").read_bytes()
    for folder, schema in (("GazetteTestV1", "1"), ("GazetteTestV11", "1.1")):
        toc = (f"## Interface: {interfaces}\n## Title: Gazette Test - Schema {schema}\n"
               "## Version: 1.0.0\n## X-AddonGazette: 1\n\nGazetteProvider.lua\n")
        yield f"{folder}/{folder}.toc", toc.encode()
        yield f"{folder}/GazetteProvider.lua", lua
        yield f"{folder}/LICENSE", (ROOT / "LICENSE").read_bytes()


def pack(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries:
            info = zipfile.ZipInfo(name)
            info.create_system = 3  # Store Unix permissions on every build host.
            info.external_attr = 0o644 << 16
            archive.writestr(info, data, zipfile.ZIP_DEFLATED)
    print(path.relative_to(ROOT))


def build_site():
    if __package__:
        from . import directory
    else:
        import directory

    site = ROOT / "site"
    pages = ROOT / "dist/pages"
    header = (site / "header.html").read_text()
    shared = (site / "common.css").read_text()
    theme = (site / "theme.js").read_text()

    def write(folder, html, link, scripts):
        html = html.replace("<!-- shared header -->", header.replace("<!-- cross-link -->", link))
        css = shared + (site / folder / "style.css").read_text()
        html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "</style>")
        for name, script in {"theme": theme, **scripts}.items():
            html = html.replace(f'<script src="{name}.js"></script>',
                                "<script>\n" + script.replace("</", r"<\/") + "\n</script>")
        target = pages / folder / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        print(target.relative_to(ROOT))

    template = (EXAMPLES / "CHANGELOG.md").read_text(encoding="utf-8")
    scripts = {"adapter": "const GAZETTE_ADAPTER = " + json.dumps(adapter(), ensure_ascii=False) + ";"
                          + "\nconst GAZETTE_TEMPLATE = " + json.dumps(template, ensure_ascii=False) + ";",
               **{name: (site / (name + ".js")).read_text()
                  for name in ("changelog", "generator", "workflow", "app")}}
    # Pages can offer the new Action from the verified commit even before the next release tag.
    sha = os.environ.get("GITHUB_SHA", "")
    if (os.environ.get("GITHUB_REPOSITORY") == "simonjacknine/addongazette"
            and os.environ.get("GITHUB_REF") == "refs/heads/main" and re.fullmatch("[0-9a-f]{40}", sha)):
        scripts["workflow"] = f'const GAZETTE_BIGWIGS_REF = "{sha}";\n' + scripts["workflow"]
    write("", (site / "index.html").read_text(),
          '<a class="cross-link" href="addons/index.html" target="_blank" rel="noopener">Directory</a>', scripts)
    write("addons", directory.render(pages / "addons"),
          '<a class="cross-link" href="../index.html">Provider Studio</a>',
          {"directory": (site / "addons/directory.js").read_text()})
    (pages / ".nojekyll").touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="copy the Basic adapter to other providers")
    parser.add_argument("--test-providers", action="store_true", help="also build a separate in-game schema test ZIP")
    args = parser.parse_args()
    runtime = [(p.relative_to(ROOT).as_posix(), p.read_bytes())
               for p in sorted((ROOT / "AddonGazette").rglob("*")) if p.suffix in (".lua", ".toc", ".tga")]
    runtime.append(("AddonGazette/LICENSE", (ROOT / "LICENSE").read_bytes()))
    manifest = (ROOT / "AddonGazette/AddonGazette.toc").read_text(encoding="utf-8")
    check_interfaces(manifest.splitlines(), "AddonGazette.toc")
    version = re.search(r"^## Version: (\d+\.\d+\.\d+)$", manifest, re.MULTILINE)
    if not version:
        raise ValueError("Missing or invalid Gazette version in AddonGazette.toc")
    files = list(example_files(args.sync))
    pack(EXAMPLES / "GazetteExamples.zip", files)
    pack(ROOT / f"dist/AddonGazette-{version[1]}.zip", runtime)
    if args.test_providers:
        pack(ROOT / "dist/GazetteTestProviders.zip", fixture_files())
    build_site()


if __name__ == "__main__":
    main()
