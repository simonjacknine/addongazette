"""Public CLI and release pipeline regression tests. No network or external repos."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools/gazette"
LOG = r"""# Changelog

## [Unreleased]
- Draft

```md
## 2.0.0
```
## [1.10.0] - 2026-12-12
### Added
- Neue **Kartenfilter** für [Quests](https://example.org).
### Changed
- Die Suche reagiert
  schneller.
### Fixed
- Pfad "C:\Karte" und ]] -- Ende
### Deprecated
- Befehle
### Removed
- Menü
### Security
- Prüfen

## 1.9.9
- Hello
  world.

[1.10.0]: https://example.org
"""


class Generation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.log = self.root / "CHANGELOG.md"
        self.log.write_text(LOG)
        self.toc = self.root / "Atlas.toc"
        self.manifest("1.10.0")
        self.output = self.root / "GazetteProvider.lua"

    def manifest(self, version):
        self.toc.write_text(f"## Version: {version}\nGazetteProvider.lua\n")

    def cli(self, *args, error=None):
        result = subprocess.run([sys.executable, CLI, *args], cwd=self.root, text=True,
                                capture_output=True, timeout=30)
        if error is not None:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def provider(self, locale="deDE"):
        lua = LuaRuntime()
        lua.execute("local loc=...; function GetLocale() return loc end", locale)
        lua.execute(self.output.read_text(), "Atlas", lua.table())
        return lua.globals().AddonGazettePendingV1[1][2]

    def test_numeric_preview_generate_and_replay(self):
        flags = ["--toc",self.toc,"--tag","v1.10.0","--content-locale","deDE"]
        preview = self.cli("preview", *flags).stdout
        self.assertFalse(self.output.exists())
        self.assertEqual(preview,self.cli("generate","--dry-run",*flags).stdout)
        self.cli("generate",*flags)
        self.assertEqual(preview,self.output.read_text())
        self.cli("generate",*flags)
        self.assertEqual(preview,self.output.read_text())
        self.assertIn((ROOT/"LICENSE").read_text().strip(),preview)
        self.assertNotIn("Draft",preview)
        p=self.provider()
        self.assertEqual((p.currentReleaseId,p.currentVersion,p.profile.locale),(1010000,"1.10.0","deDE"))
        rows=p.getReleases(None)
        self.assertEqual((len(rows),rows[1].id,rows[1].lines[1]),(2,1009009,"Hello world."))
        r=p.getReleases(1009009)[1]
        self.assertEqual(r.date,"2026-12-12")
        self.assertEqual([r.changes[i].type for i in range(1,7)],
                         ["new","improved","fixed","important","important","important"])
        self.assertEqual(r.lines[1],"Neue Kartenfilter für Quests.")
        self.assertEqual(r.lines[2],"Die Suche reagiert schneller.")
        self.assertIn('C:\\Karte',r.lines[3])
        self.assertIn("Security",r.lines[6])
        self.cli("validate",self.output,"--toc",self.toc)

    def test_select_tag_and_use_final_toc_spelling(self):
        self.manifest("v1.9.9")
        self.cli("generate","--toc",self.toc)
        p=self.provider()
        self.assertEqual((p.currentVersion,p.currentReleaseId),("v1.9.9",1009009))
        self.assertNotIn("Kartenfilter",self.output.read_text())
        before=self.output.read_bytes()
        self.cli("generate","--toc",self.toc,"--tag","v1.10.0",error="TOC version")
        self.assertEqual(before,self.output.read_bytes())

    def test_bad_sources_and_edited_providers_are_protected(self):
        for text,reason in [
            ("## 1.0.0\n- One\n## [v1.0.0]\n- Two","duplicate"),
            ("## 1.0.0\n### Typos\n- Whoops","CHANGELOG.md:2"),
            ("## 1.0.0\n### Added","empty"),
            ("## 1.0.0\n- A","not found"),
            ("## 1.0.0-beta.1\n- Beta","numeric"),
            ("## 1.1000.0\n- Too big","numeric"),
            ("## 0.0.0\n- Zero","numeric"),
            ("## 1.0.0\n- "+"ä"*1025,"2048")]:
            with self.subTest(reason=reason):
                self.log.write_text(text)
                extra=["--tag","1.1.0"] if reason=="not found" else []
                self.cli("generate",*extra,error=reason)
                self.assertFalse(self.output.exists())
        self.log.write_text(LOG)
        self.output.write_text("-- handwritten")
        self.cli("generate",error="overwrite")
        self.assertEqual(self.output.read_text(),"-- handwritten")

    def test_real_changelog(self):
        self.cli("generate","--changelog",ROOT/"CHANGELOG.md")
        p=self.provider()
        self.assertEqual(p.currentReleaseId,1000000)
        self.assertEqual(len(p.getReleases(None)[1].lines),
                         sum(line.startswith("- ") for line in (ROOT/"CHANGELOG.md").read_text().splitlines()))
