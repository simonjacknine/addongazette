"""Checkout-level BigWigs preparation. No network or packager needed."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOC = "## Interface: 120107\n## Version: @project-version@\nGazetteProvider.lua\n"


class BigWigsPreparation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {"PATH": os.environ["PATH"], "HOME": tmp.name, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_ALLOW_PROTOCOL": "file", "PYTHONUTF8": "1"}
        if os.name == "nt":
            # Node needs the Windows system directory in this isolated environment.
            self.env["SystemRoot"] = os.environ["SystemRoot"]
        self.provider = self.root / "GazetteProvider.lua"
        self.toc = self.root / "Atlas.toc"
        self.meta = self.root / ".pkgmeta"
        self.toc.write_text(TOC)
        (self.root / "CHANGELOG.md").write_text("## [1.2.3] - 2026-12-15\n### Fixed\n- Reload safely.\n")
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "-qm", "Release")
        self.git("tag", "v1.2.3")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True)

    def cli(self, mode, *args, error=None):
        output = subprocess.run(
            [sys.executable, ROOT / "tools/gazette", mode, "--packager", "bigwigs", *args],
            cwd=self.root, env=self.env, capture_output=True, encoding="utf-8", check=False, timeout=30,
        )
        self.assertNotIn("Traceback", output.stderr)
        if error is not None:
            self.assertNotEqual(output.returncode, 0)
            self.assertIn(error, output.stderr)
        else:
            self.assertEqual(output.returncode, 0, output.stderr)
        return output.stdout

    def test_preview_and_dry_run_never_write_or_stage(self):
        for command in [("preview",), ("generate", "--dry-run")]:
            lua = self.cli(*command)
            self.assertIn('["version"] = "v1.2.3"', lua)
            self.assertFalse(self.meta.exists())
            self.assertFalse(self.provider.exists())
            self.assertEqual(self.git("status", "--porcelain"), "")

    def test_detect_single_git_tag_match_manifest_and_preserve_unrelated_index(self):
        self.toc.write_text(TOC.replace("GazetteProvider.lua",
                                       "#@non-debug@\n# GazetteProvider.lua\n#@end-non-debug@"))
        (self.root / "Other.lua").write_text("-- unrelated")
        self.git("add", "Other.lua")
        self.cli("generate")
        before = self.meta.read_bytes()
        self.cli("generate")
        self.assertEqual(before, self.meta.read_bytes())
        self.assertEqual(self.git("diff", "--cached", "--name-only").splitlines(),
                         ["GazetteProvider.lua", "Other.lua"])
        self.assertEqual(self.meta.read_text().count("addon-gazette"), 1)
        self.assertIn("@project-version@", self.toc.read_text())

    def test_protect_source_and_respect_opt_out(self):
        self.provider.write_text("-- Handwritten")
        self.cli("generate", error="handwritten")
        self.assertEqual(self.provider.read_text(), "-- Handwritten")
        self.cli("validate", error="untracked")
        self.assertFalse(self.meta.exists())
        self.meta.write_text("ignore:\n  - GazetteProvider.lua\n")
        self.cli("generate", error="ignore")
        self.assertEqual(self.meta.read_text(), "ignore:\n  - GazetteProvider.lua\n")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_custom_paths_alternative_meta_and_digest_output(self):
        custom = self.root / "retail.pkgmeta"
        custom.write_text("package-as: Atlas\n")
        self.toc.write_text(TOC.replace("GazetteProvider.lua", r"Notes\Provider.lua"))
        paths = ["--pkgmeta", custom, "--provider", "Notes/Provider.lua"]
        self.cli("generate", *paths, "--no-optional-dependency")
        self.assertFalse(self.meta.exists())
        self.assertNotIn("addon-gazette", custom.read_text())
        self.assertIn("Notes/Provider.lua", custom.read_text())
        archive = self.root / "Atlas.zip"
        with ZipFile(archive, "w") as out:
            out.write(self.root / "Notes/Provider.lua", "Atlas/Notes/Provider.lua")
            out.writestr("Atlas/Atlas.toc", self.toc.read_text().replace("@project-version@", "v1.2.3"))
        before = self.git("status", "--porcelain")
        self.cli("verify-zip", *paths, "*.zip", "--github-output", ".git/output")
        digests = (self.root / ".git/output").read_text().removeprefix("archive-digests=")
        self.assertEqual(json.loads(digests), {"Atlas.zip": hashlib.sha256(archive.read_bytes()).hexdigest()})
        self.assertEqual(before, self.git("status", "--porcelain"))
        self.assertNotIn("addon-gazette", custom.read_text())
        self.cli("verify-zip", *paths, "*.zip", "--require-folder", "Atlas_Loot", error="Atlas_Loot")

    def test_bad_layout_does_not_create_provider_or_ledger(self):
        self.cli("generate", "--tag", "v1.2.4", error="exact BigWigs release tag")
        self.meta.write_text("plain-copy:\n  - Atlas.toc\n")
        self.cli("generate", error="plain-copy")
        self.meta.write_text("package-as: Atlas\n")
        variant = self.root / "Atlas_Camelot.toc"
        variant.write_text(TOC.replace("@project-version@", "1.0.0"))
        self.cli("generate", error="untracked TOC")
        self.git("add", variant)
        self.cli("generate", "--state", "ids.json", "--init-state", error="different versions")
        self.assertFalse(self.provider.exists())
        self.assertFalse((self.root / "ids.json").exists())
        self.assertEqual(self.meta.read_text(), "package-as: Atlas\n")

    def test_ambiguous_tags_need_the_triggering_github_ref(self):
        self.git("tag", "v1.2.2")
        self.cli("generate", "--tag", "v1.2.3", error="Multiple tags")
        self.env.update(GITHUB_REF="refs/tags/v1.2.3", GITHUB_REF_NAME="v1.2.3")
        self.cli("generate", "--tag", "v1.2.3")
        self.assertIn("v1.2.3", self.provider.read_text())

    def test_require_the_installed_folder_before_writing_any_state(self):
        (self.root / "Sources").mkdir()
        self.git("mv", "Atlas.toc", "Sources/Atlas.toc")
        self.cli("generate", "--toc", "Sources/Atlas.toc", "--state", "ids.json",
                 "--init-state", error="move-folders")
        self.assertFalse((self.root / "ids.json").exists())
        self.assertFalse((self.root / "Sources/GazetteProvider.lua").exists())
        self.assertFalse(self.meta.exists())
        self.git("mv", "Sources/Atlas.toc", "Atlas.toc")
        self.meta.write_text("package-as: Other\n")
        self.cli("generate", "--name", "Atlas", error="package-as")
        self.assertFalse(self.provider.exists())

    def test_checked_in_stale_toc_and_provider_do_not_match_a_new_numeric_tag(self):
        self.toc.write_text(TOC.replace("@project-version@", "1.0.0"))
        self.provider.write_bytes((ROOT / "examples/Basic/GazetteProvider.lua").read_bytes())
        self.git("add", "GazetteProvider.lua")
        self.cli("validate", error="differs from")
        self.cli("verify-zip", "*.zip", error="differs from")
        self.assertFalse(self.meta.exists())
        self.git("tag", "release-custom")
        self.env.update(GITHUB_REF="refs/tags/release-custom", GITHUB_REF_NAME="release-custom")
        self.cli("validate", "--tag", "release-custom")

    def test_auto_branch_is_scoped_to_the_inferred_addon(self):
        origin = self.root / ".origin.git"
        self.git("init", "--bare", "--quiet", origin)
        self.git("remote", "add", "origin", str(origin))
        args = ["generate", "--id-strategy", "sequence", "--state-branch", "auto"]
        self.cli(*args, error="Missing state")
        self.cli(*args, "--init-state")
        self.cli(*args)
        ledger = json.loads(self.git("--git-dir", origin, "show", "gazette-state/Atlas:gazette.json"))
        self.assertEqual(ledger["entries"][0]["id"], 1)
        self.assertEqual(ledger["entries"][0]["version"], "v1.2.3")
