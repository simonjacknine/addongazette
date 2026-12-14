"""Build both distribution archives without touching the working tree."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_reproducible_archives_with_readable_unix_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("AddonGazette", "examples", "site"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("*.zip"))
            shutil.copyfile(ROOT / "LICENSE", root / "LICENSE")
            (root / "tools").mkdir()
            script = root / "tools/build.py"
            for name in ("build.py", "directory.py", "registration.py"):
                shutil.copyfile(ROOT / "tools" / name, script.with_name(name))
            toc = (root / "AddonGazette/AddonGazette.toc").read_text(encoding="utf-8")
            version = next(line.removeprefix("## Version: ").strip() for line in toc.splitlines()
                           if line.startswith("## Version: "))
            archives = [root / f"dist/AddonGazette-{version}.zip", root / "examples/GazetteExamples.zip"]
            subprocess.run([sys.executable, script], check=True, stdout=subprocess.DEVNULL)
            first = [path.read_bytes() for path in archives]
            with ZipFile(archives[0]) as package:
                for icon in ("AddonGazette", "AddonGazette-Minimap"):
                    asset = f"AddonGazette/Media/{icon}.tga"
                    self.assertEqual(package.read(asset), (ROOT / asset).read_bytes())
            subprocess.run([sys.executable, script], check=True, stdout=subprocess.DEVNULL)
            for path, data in zip(archives, first):
                self.assertEqual(path.read_bytes(), data, path.name)
                with ZipFile(path) as archive:
                    self.assertTrue(archive.infolist())
                    for entry in archive.infolist():
                        self.assertEqual(entry.create_system, 3, entry.filename)
                        self.assertEqual((entry.external_attr >> 16) & 0o777, 0o644, entry.filename)
                        self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))
