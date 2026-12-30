"""Build reproducible addon and example archives using only the standard library."""
import argparse
import base64
import json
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
EDITION_FILES = ("AddonGazette/Media/TravelCover.tga", "AddonGazette/Media/TravelSpread.tga",
                 "site/art/TravelCover.png")
MEDIA = {"AddonGazette", "AddonGazette-Minimap", "NewsWatermark", "TravelCover", "TravelSpread",
         "TravelInk", "TravelQuill", "TravelInkwell"}


def opening_edition(version, sync=False):
    """Count releases since the last original cover. Rebuilds never advance the queue."""
    notes = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    releases = re.findall(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}$", notes, re.MULTILINE)
    if not releases or releases[0] != version or "1.5.2" not in releases or len(set(releases)) != len(releases):
        raise ValueError("Check the TOC version and dated CHANGELOG.md releases back to 1.5.2")
    # Preview the first issue on the development branch before the first version bump.
    number = max(1, releases.index("1.5.2"))
    choices = list((ROOT / "art/editions").glob(f"{number:02d}-*"))
    if len(choices) != 1:
        raise ValueError(f"Expected one art/editions/{number:02d}-* directory for {version}. See AGENTS.md")
    edition = choices[0]
    files = {ROOT / path: (edition / Path(path).name).read_bytes() for path in EDITION_FILES}
    for path, data in files.items():
        if path.is_file() and path.read_bytes() == data:
            continue
        if not sync:
            raise ValueError(f"{path.name} does not match {edition.name}. Run python3 tools/build.py --sync-edition")
        path.write_bytes(data)
    return edition


def runtime_files():
    """Only the current cover and spread belong in the installable addon."""
    paths = sorted((ROOT / "AddonGazette").rglob("*"))
    textures = {p.relative_to(ROOT / "AddonGazette") for p in paths if p.suffix.lower() == ".tga"}
    expected = {Path("Media") / (name + ".tga") for name in MEDIA}
    if textures != expected:
        raise ValueError(f"Missing or unexpected addon textures: {sorted(map(str, textures ^ expected))}")
    files = [(p.relative_to(ROOT).as_posix(), p.read_bytes())
             for p in paths if p.suffix in (".lua", ".toc", ".tga")]
    files.append(("AddonGazette/LICENSE", (ROOT / "LICENSE").read_bytes()))
    return files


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


def site_fonts(site):
    """Bundle the same typefaces and notices in both standalone pages."""
    rules = []
    for stem, family, weight in (("newsreader", "Gazette", "520"), ("cinzel", "Cinzel", "600"),
                                 ("ibmplexmono", "Plex", "500"), ("sourcesans3", "Source", "400 700")):
        license_text = (site / f"fonts/{stem}-OFL.txt").read_text()
        rules.append("/* " + license_text + " */")
        for style in (("normal", "italic") if stem == "newsreader" else ("normal",)):
            filename = stem + ("-italic" if style == "italic" else "")
            rules.append(f"@font-face{{font-family:{family};font-weight:{weight};font-style:{style};"
                         f"font-display:swap;src:url('@@asset:fonts/{filename}.woff2@@') format('woff2')}}")
    return "\n".join(rules)


def studio_data(projects):
    # Reuse the game's nib coordinates and texture atlas to draw the masthead.
    source = (EXAMPLES.parent / "AddonGazette/UI/Opening.lua").read_text()
    table = source.split("local poses = {", 1)[1].split("local pageSize", 1)[0]
    poses = [list(map(int, row.split(","))) for row in re.findall(r"\{([\d,]+)\}", table)]
    if not poses or any(len(row) != 6 for row in poses):
        raise ValueError("Invalid Travel Edition poses")
    docs = EXAMPLES.parent / "docs/AI_START.md"
    prompt = docs.read_text().split("```text\n", 1)[1].split("```", 1)[0].strip() if docs.exists() else ""
    data = {
        "ADAPTER": adapter(),
        "TEMPLATE": (EXAMPLES / "CHANGELOG.md").read_text(encoding="utf-8"),
        "PROJECTS": [item for item in projects if item["status"] == "verified"],
        "POSES": poses,
        "PROMPT": prompt,
    }
    return "\n".join(f"const GAZETTE_{key} = {json.dumps(value, ensure_ascii=False)};"
                     for key, value in data.items())


def build_site():
    if __package__:
        from . import directory
    else:
        import directory

    site = ROOT / "site"
    pages = ROOT / "dist/pages"
    fonts = site_fonts(site)
    theme = (site / "theme.js").read_text()
    sections = ("automation", "check", "publish")

    def embed(match):
        path = site / match[1]
        mime = {".png": "image/png", ".woff2": "font/woff2"}[path.suffix]
        return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")

    def write(folder, html, sheets, scripts):
        css = "\n".join([fonts, *((site / name).read_text() for name in sheets)])
        html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "</style>")
        html = re.sub(r"@@asset:([A-Za-z0-9_/-]+\.(?:png|woff2))@@", embed, html)
        for name, script in {"theme": theme, **scripts}.items():
            html = html.replace(f'<script src="{name}.js"></script>',
                                "<script>\n" + re.sub(r"</(?=script\b)", r"<\\/", script, flags=re.I) + "\n</script>")
        target = pages / folder / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        print(target.relative_to(ROOT))

    header = (site / "header.html").read_text().replace(
        "<!-- cross-link -->", '<a class="cross-link" href="../index.html">Provider Studio</a>')
    listing = directory.render(pages / "addons")
    write("addons", listing.replace("<!-- shared header -->", header), ["common.css", "addons/style.css"],
          {"directory": (site / "addons/directory.js").read_text()})

    projects = json.loads((pages / "addons/addons.json").read_text())["projects"]
    studio = (site / "index.html").read_text()
    for name in sections:
        studio = studio.replace(f"<!-- {name} -->", (site / f"{name}.html").read_text())
    scripts = {"adapter": studio_data(projects)}
    for name in ("changelog", "generator", "workflow", "scene", "inspect", *sections, "app"):
        scripts[name] = (site / f"{name}.js").read_text()
    write("", studio, ["style.css", *(name + ".css" for name in sections)], scripts)
    (pages / "privacy.html").write_bytes((site / "privacy.html").read_bytes())
    (pages / ".nojekyll").touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="copy the Basic adapter to other providers")
    parser.add_argument("--sync-edition", action="store_true", help="install this release's newspaper and Studio cover")
    parser.add_argument("--test-providers", action="store_true", help="also build a separate in-game schema test ZIP")
    args = parser.parse_args()
    manifest = (ROOT / "AddonGazette/AddonGazette.toc").read_text(encoding="utf-8")
    check_interfaces(manifest.splitlines(), "AddonGazette.toc")
    version = re.search(r"^## Version: (\d+\.\d+\.\d+)$", manifest, re.MULTILINE)
    if not version:
        raise ValueError("Missing or invalid Gazette version in AddonGazette.toc")
    edition = opening_edition(version[1], args.sync_edition)
    print(f"Opening edition: {edition.name}")
    runtime = runtime_files()
    files = list(example_files(args.sync))
    pack(EXAMPLES / "GazetteExamples.zip", files)
    pack(ROOT / f"dist/AddonGazette-{version[1]}.zip", runtime)
    if args.test_providers:
        pack(ROOT / "dist/GazetteTestProviders.zip", fixture_files())
    build_site()


if __name__ == "__main__":
    main()
