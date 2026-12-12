"""Build reproducible addon and example archives using only the standard library."""
import argparse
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
            archive.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED)
    print(path.relative_to(ROOT))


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


if __name__ == "__main__":
    main()
