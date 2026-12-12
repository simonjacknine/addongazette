"""Build reproducible addon and example archives using only the standard library."""
import argparse
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
MARKER = "-- Addon Gazette API v1."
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
        yield f"{folder}/{folder}.toc", path.with_name(name + ".toc").read_bytes()
        yield f"{folder}/GazetteProvider.lua", expected.encode()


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
    site = ROOT / "site"
    html = (site / "index.html").read_text()
    html = html.replace('<link rel="stylesheet" href="style.css">',
                        "<style>\n" + (site / "style.css").read_text() + "</style>")
    scripts = {"adapter": "const GAZETTE_ADAPTER = " + json.dumps(adapter(), ensure_ascii=False) + ";",
               **{name: (site / (name + ".js")).read_text()
                  for name in ("theme", "changelog", "generator", "workflow", "app")}}
    for name, script in scripts.items():
        html = html.replace(f'<script src="{name}.js"></script>',
                            "<script>\n" + script.replace("</", r"<\/") + "\n</script>")
    target = ROOT / "dist/pages/index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html)
    target.with_name(".nojekyll").touch()
    print(target.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="copy the Basic adapter to other providers")
    args = parser.parse_args()
    files = list(example_files(args.sync))
    pack(EXAMPLES / "GazetteExamples.zip", files)
    runtime = [(p.relative_to(ROOT).as_posix(), p.read_bytes())
               for p in sorted((ROOT / "AddonGazette").rglob("*")) if p.suffix in (".lua", ".toc")]
    runtime.append(("AddonGazette/LICENSE", (ROOT / "LICENSE").read_bytes()))
    pack(ROOT / "dist/AddonGazette-1.0.0.zip", runtime)
    build_site()


if __name__ == "__main__":
    main()
