"""Build both distribution archives without touching the working tree."""
from pathlib import Path
from html.parser import HTMLParser
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_studio_starts_with_choices_and_embeds_every_route(self):
        from tools import build
        from unittest.mock import patch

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
            for folder in ("AddonGazette", "examples", "site", "tools"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("*.zip", "__pycache__"))
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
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
            for folder in ("AddonGazette", "examples", "site"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("*.zip"))
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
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
                for icon in ("AddonGazette", "AddonGazette-Minimap", "TravelCover", "TravelSpread",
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
