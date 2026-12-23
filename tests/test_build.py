"""Build both distribution archives without touching the working tree."""
from hashlib import sha256
from pathlib import Path
from html.parser import HTMLParser
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import build


ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_studio_starts_with_choices_and_embeds_every_route(self):
        class Studio(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids = {}
                self.paths = set()
                self.scripts = []

            def handle_starttag(self, tag, attrs):
                fields = dict(attrs)
                if "id" in fields:
                    self.ids.setdefault(fields["id"], []).append(fields)
                if tag == "a":
                    self.paths.add(fields["href"])
                if tag == "script" and "src" in fields:
                    self.scripts.append(fields["src"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "site", root / "site")
            with patch.object(build, "ROOT", root):
                build.build_site()
            page = Studio()
            page.feed((root / "dist/pages/index.html").read_text(encoding="utf-8"))
        self.assertFalse(page.scripts, "The standalone page must work offline")
        self.assertEqual([key for key, items in page.ids.items() if len(items) != 1], [])
        self.assertNotIn("hidden", page.ids["start"][0])
        for route in ("write", "import", "workflow"):
            self.assertIn("#" + route, page.paths)
            self.assertIn("hidden", page.ids[route][0])
        self.assertEqual(page.ids["upload"][0]["type"], "file")
        self.assertIn("disabled", page.ids["download"][0])
        self.assertIn("disabled", page.ids["workflowSave"][0])

    def test_build_rejects_stale_or_duplicate_interfaces_before_packing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("AddonGazette", "examples", "site", "tools", "art"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("*.zip", "__pycache__"))
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
            shutil.copyfile(ROOT / "CHANGELOG.md", root / "CHANGELOG.md")
            for name, value in (("AddonGazette/AddonGazette.toc", "16001"),
                                ("examples/Basic/Basic.toc", "11509,20506,50504,16001,120107,11509")):
                path = root / name
                original = path.read_text()
                path.write_text(f"## Interface: {value}\n" + original.split("\n", 1)[1])
                result = subprocess.run([sys.executable, root / "tools/build.py"], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Interface", result.stderr)
                self.assertFalse((root / "examples/GazetteExamples.zip").exists())
                path.write_text(original)

    def test_reproducible_archives_with_readable_unix_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("AddonGazette", "examples", "site", "art"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("*.zip"))
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
            shutil.copyfile(ROOT / "CHANGELOG.md", root / "CHANGELOG.md")
            (root / "tools").mkdir()
            script = root / "tools/build.py"
            for file in (ROOT / "tools").glob("*.py"):
                shutil.copyfile(file, script.with_name(file.name))
            toc = (root / "AddonGazette/AddonGazette.toc").read_text(encoding="utf-8")
            version = next(line.removeprefix("## Version: ").strip() for line in toc.splitlines()
                           if line.startswith("## Version: "))
            archives = [root / f"dist/AddonGazette-{version}.zip", root / "examples/GazetteExamples.zip"]
            subprocess.run([sys.executable, script], check=True, stdout=subprocess.DEVNULL)
            first = [path.read_bytes() for path in archives]
            with ZipFile(archives[0]) as package:
                # The empty-state print needs transparent edges on the native reader background.
                art = package.read("AddonGazette/Media/NewsWatermark.tga")
                self.assertEqual(art[2], 2)
                self.assertEqual(art[12:18], b"\x00\x02\x00\x01\x20\x08")
                self.assertEqual(len(art), 18 + 512 * 256 * 4)
                self.assertEqual((min(art[21::4]), max(art[21::4])), (0, 255))
                for icon in ("AddonGazette", "AddonGazette-Minimap", "NewsWatermark", "TravelCover", "TravelSpread",
                             "TravelInk", "TravelQuill", "TravelInkwell"):
                    asset = f"AddonGazette/Media/{icon}.tga"
                    self.assertEqual(package.read(asset), (ROOT / asset).read_bytes())
            subprocess.run([sys.executable, script], check=True, stdout=subprocess.DEVNULL)
            for path, data in zip(archives, first):
                self.assertEqual(path.read_bytes(), data, path.name)
                with ZipFile(path) as archive:
                    self.assertTrue(archive.infolist())
                    manifests = [name for name in archive.namelist() if name.endswith(".toc")]
                    self.assertEqual(len(manifests), 1 if path == archives[0] else 5)
                    for name in manifests:
                        self.assertEqual(name, f"{Path(name).stem}/{Path(name).stem}.toc")
                        lines = archive.read(name).decode().splitlines()
                        values = [line.split(":")[1] for line in lines if line.startswith("## Interface:")]
                        self.assertEqual(len(values), 1)
                        self.assertCountEqual([int(v) for v in values[0].split(",")],
                                              [11509, 20506, 50504, 16001, 120107])
                    for entry in archive.infolist():
                        self.assertEqual(entry.create_system, 3, entry.filename)
                        self.assertEqual((entry.external_attr >> 16) & 0o777, 0o644, entry.filename)
                        self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))

    def test_newspaper_textures_preserve_the_quill_and_page_formats(self):
        seen = set()
        for issue in (ROOT / "art/editions").glob("[0-9]*-*"):
            for stem, width in (("TravelCover", 512), ("TravelSpread", 1024)):
                with self.subTest(issue=issue.name, texture=stem):
                    data = (issue / (stem + ".tga")).read_bytes()
                    digest = sha256(data).digest()
                    self.assertNotIn(digest, seen)
                    seen.add(digest)
                    self.assertEqual(len(data), 18 + width * 512 * 3)
                    self.assertEqual(data[2], 2)  # Uncompressed true color, bottom-up.
                    self.assertEqual(data[12:18], width.to_bytes(2, "little") + b"\x00\x02\x18\x00")
                    if stem == "TravelCover":
                        # Original 96 rows shared with the TravelInk writing atlas.
                        self.assertEqual(sha256(data[-96 * 512 * 3:]).hexdigest(),
                                         "aab2c9565689eea55147d615e073696022d61543fb307767aa635b007c66898b")

    def test_one_matching_newspaper_per_release(self):
        issues = sorted((ROOT / "art/editions").glob("[0-9]*-*"))
        self.assertEqual([p.name for p in issues[:5]], [
            "01-barrens", "02-forge", "03-ashenvale", "04-wailing-caverns", "05-first-gold",
        ])
        with tempfile.TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            root = Path(tmp)
            for folder in ("AddonGazette", "site/art", "art"):
                shutil.copytree(ROOT / folder, root / folder)
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
            history = "## [1.5.2] - 2026-12-22\n"
            for number, issue in enumerate(issues, 1):
                with self.subTest(issue=issue.name):
                    version = f"2.{number}.0"
                    history = f"## [{version}] - 2027-01-01\n" + history
                    (root / "CHANGELOG.md").write_text("## [Unreleased]\n" + history)
                    with self.assertRaisesRegex(ValueError, "TOC"):
                        build.opening_edition("1.5.2", sync=True)
                    if number > 1:
                        with self.assertRaisesRegex(ValueError, "--sync-edition"):
                            build.opening_edition(version)
                    build.opening_edition(version, sync=True)
                    self.assertEqual(build.opening_edition(version).name, issue.name)
                    self.assertEqual((root / "site/art/TravelCover.png").read_bytes(),
                                     (issue / "TravelCover.png").read_bytes())
                    archive = root / "addon.zip"
                    build.pack(archive, build.runtime_files())
                    with ZipFile(archive) as package:
                        textures = [n for n in package.namelist() if n.endswith(".tga")]
                        self.assertCountEqual(textures, [f"AddonGazette/Media/{name}.tga" for name in build.MEDIA])
                        for file in ("TravelCover.tga", "TravelSpread.tga"):
                            self.assertEqual(package.read(f"AddonGazette/Media/{file}"), (issue / file).read_bytes())
            (root / "AddonGazette/Media/TravelSpread.tga").write_bytes(b"wrong spread")
            with self.assertRaisesRegex(ValueError, "TravelSpread"):
                build.opening_edition(version)
            (root / "CHANGELOG.md").write_text("## [3.0.0] - 2028-01-01\n" + history)
            with self.assertRaisesRegex(ValueError, "art/editions"):
                build.opening_edition("3.0.0", sync=True)

    def test_backup_textures_do_not_ship(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            shutil.copytree(ROOT / "AddonGazette", build.ROOT / "AddonGazette")
            (build.ROOT / "AddonGazette/Media/TravelSpread-old.tga").touch()
            with self.assertRaisesRegex(ValueError, "TravelSpread-old"):
                build.runtime_files()
