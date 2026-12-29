"""BigWigs Packager's generated Markdown as a single-release CLI input."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

CLI = Path(__file__).resolve().parents[1] / "tools/gazette"
LINKED = r"""# Example Addon

## [v1.2.3](https://github.com/example/MyAddon/tree/v1.2.3) (2026-12-16)
[Full Changelog](https://github.com/example/MyAddon/compare/v1.2.2...v1.2.3) [Previous Releases](https://github.com/example/MyAddon/releases)

- fix(ui): Restore saved\_filters.
    Private body
    - Nested bullet
    ## Older version
- Add a **blue** pin.
- feat: Quest tracking.
- refactor!: Reset the cache.
"""


class BigWigsSource(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "Packager.md"
        self.output = self.root / "GazetteProvider.lua"

    def generate(self, source, *args, error=None):
        self.path.write_bytes(source.encode("utf-8-sig").replace(b"\n", b"\r\n"))
        result = subprocess.run(
            [sys.executable, CLI, "generate", "--source", "bigwigs", "--changelog", self.path, *args],
            cwd=self.root, text=True, capture_output=True, check=False, timeout=30,
        )
        self.assertNotIn("Traceback", result.stderr)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertFalse(self.output.exists())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.output.read_text()

    def test_linked_changelog_with_translation(self):
        (self.root / "Atlas.toc").write_text("## Version: v1.2.3\nGazetteProvider.lua\n")
        (self.root / "de.md").write_text("### Fixed\n- Filter wiederhergestellt.")
        data = self.generate(LINKED, "--toc", "Atlas.toc", "--translation", "deDE=de.md")
        for excluded in ("Example Addon", "github.com", "Full Changelog", "Previous Releases",
                         "Private body", "Nested bullet", "Older version"):
            self.assertNotIn(excluded, data)
        self.assertIn("Filter wiederhergestellt.", data)
        lua = LuaRuntime()
        lua.execute("function GetLocale() return 'enUS' end")
        lua.execute(data, "Atlas", lua.table())
        provider = lua.globals().AddonGazettePendingV1[1][2]
        self.assertEqual((provider.currentVersion, provider.currentReleaseId), ("v1.2.3", 1002003))
        rows = provider.getReleases(None)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[1].date, "2026-12-16")
        changes = rows[1].changes
        self.assertEqual(
            [(changes[i].type, changes[i].text) for i in range(1, len(changes) + 1)],
            [("fixed", "Restore saved_filters."), ("changed", "Add a blue pin."),
             ("added", "Quest tracking."), ("important", "Reset the cache.")],
        )

    def test_plain_version_and_short_tag_with_sequence(self):
        data = self.generate(
            "# My Addon\n\n## 431.1 (2026-12-16)\n\n- New filters\n",
            "--tag", "v431.1", "--id-strategy", "sequence", "--state", "state.json", "--init-state",
        )
        self.assertIn("New filters", data)
        self.assertIn('"431.1"', data)

    def test_suffix_and_toc_spelling(self):
        (self.root / "Atlas.toc").write_text("## Version: 1.2.3\nGazetteProvider.lua\n")
        data = self.generate(
            LINKED.replace("v1.2.3", "v1.2.3-hotfix"), "--tag", "v1.2.3-hotfix",
            "--tag-suffix=-hotfix", "--toc", "Atlas.toc",
        )
        self.assertIn('"1.2.3"', data)
        self.assertNotIn("hotfix", data)

    def test_reject_ambiguous_malformed_or_empty_input(self):
        self.generate(LINKED, error="tag or final TOC")
        for source, error in [
            (LINKED.replace("v1.2.3", "v1.2.4"), "version"),
            (LINKED.replace("2026-12-16", "2026-02-31"), "date"),
            (LINKED.split("- fix")[0], "empty"),
            (LINKED + "- Another change\n" * 189, "192 changes"),
            (LINKED + "\n## 1.2.2 (2026-01-01)\n- Old\n", "BigWigs"),
            (LINKED + "\nUnrecognized text\n", "BigWigs"),
            ("# Changelog\n## [1.2.3] - 2026-12-16\n- One", "BigWigs"),
        ]:
            with self.subTest(error=error):
                self.generate(source, "--tag", "1.2.3", error=error)
