"""Exercise the real BigWigs packager in disposable Git repositories, without uploads."""

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACKAGER = os.environ.get("BIGWIGS_RELEASE_SH")
# BigWigsMods/packager v2.7.0 (01e8631a69c69d7654c788d152630d5fed9e3812).
PACKAGER_SHA256 = "7790a5ff791ce307a0931b233a4ca0d53553c8583f1f49c19eeb43b95adc773c"
PROVIDER = "GazetteProvider.lua"
TAG = "v1.2.3"
TOC = """## Interface: 120107
## Title: Atlas
## Version: @project-version@
Main.lua
GazetteProvider.lua
"""


@unittest.skipUnless(PACKAGER, "Set BIGWIGS_RELEASE_SH to BigWigs packager v2.7.0 release.sh")
class BigWigsIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = Path(PACKAGER).resolve()
        if hashlib.sha256(cls.script.read_bytes()).hexdigest() != PACKAGER_SHA256:
            raise ValueError("Unexpected BigWigs packager checksum")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "checkout"
        self.root.mkdir()
        self.release = self.root / ".release"
        # Do not inherit CI secrets, runner flags, hooks or remote Git configuration.
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": temp.name,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
        }
        self.command("git", "init", "-q")
        # This remote only supplies the URLs in the generated Markdown.
        self.command("git", "remote", "add", "origin", "https://github.com/example/Atlas.git")
        self.command("git", "commit", "--allow-empty", "-qm", "feat: Earlier change")
        self.command("git", "tag", "v1.2.2")

    def command(self, *args, error=None):
        result = subprocess.run(
            args, cwd=self.root, env=self.env, text=True, capture_output=True, check=False, timeout=30
        )
        if error is None:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        return result.stdout

    def checkout(self, meta="", toc=TOC, folder=".", tag=TAG):
        self.tag = tag
        self.zip = self.release / f"Atlas-{tag}.zip"
        addon = self.root / folder
        addon.mkdir(exist_ok=True)
        (addon / "Atlas.toc").write_text(toc)
        (addon / "Main.lua").write_text("local name = ...\n")
        if meta is not None:
            (self.root / ".pkgmeta").write_text("package-as: Atlas\n" + meta)
        (self.root / "CHANGELOG.md").write_text(
            "## [Unreleased]\n- Draft\n## [1.2.3] - 2026-12-15\n### Fixed\n"
            "- Show @project-version@ literally.\n"
        )
        self.command("git", "add", ".")
        self.command("git", "commit", "-qm", "fix: Keep map open", "-m", "Internal details")
        self.command("git", "tag", "-a", tag, "-m", "Release")
        return addon / PROVIDER

    def gazette(self, *args, error=None):
        return self.command(
            sys.executable, ROOT / "tools/gazette", *args, "--packager", "bigwigs",
            "--tag", self.tag, error=error,
        )

    def pack(self, *args, error=None):
        # Inspect the relation map the packager actually parsed before its -d exit.
        return self.command(
            "bash", "-c", 'trap "declare -p relations" EXIT; source "$@"',
            "bash", self.script, "-d", *args, error=error,
        )

    def test_ignored_provider_and_five_split_tocs(self):
        (self.root / ".gitignore").write_text(PROVIDER + "\n")
        interfaces = (
            "## Interface-Classic: 11509\n## Interface-BCC: 20506\n"
            "## Interface-Mists: 50504\n## Interface-Forever: 16001\n"
        )
        provider = self.checkout(
            "optional-dependencies:\n  - example-addon\n",
            TOC.replace("## Title:", interfaces + "## Title:"),
        )
        (self.root / "Other.lua").write_text("-- unrelated untracked file\n")
        self.gazette("generate")
        self.assertEqual(self.command("git", "diff", "--cached", "--name-only").strip(), PROVIDER)
        self.assertIn("@project-version@", (self.root / "Atlas.toc").read_text())
        output = self.pack("-S")
        for slug in ("addon-gazette", "example-addon"):
            self.assertIn(f'[{slug}]="optionalDependency"', output)
        self.gazette("verify-zip", ".release/*.zip")
        # The base TOC is Retail only. The directory must select Atlas_Camelot.toc.
        self.command(
            sys.executable, ROOT / "tools/audit_directory.py", "--verify-zip", self.zip,
            "--folder", "Atlas",
        )
        with ZipFile(self.zip) as package:
            data = package.read("Atlas/" + PROVIDER)
            self.assertEqual(data, provider.read_bytes())
            self.assertIn(b"Show @project-version@ literally.", data)
            self.assertNotIn(b"Draft", data)
            for suffix in ("", "_Vanilla", "_TBC", "_Mists", "_Camelot"):
                toc = package.read(f"Atlas/Atlas{suffix}.toc").decode().splitlines()
                self.assertIn("## Version: " + TAG, toc)
                self.assertEqual(toc.count(PROVIDER), 1)

    def test_draft_provider_can_be_packaged_without_staging_the_text(self):
        (self.root / ".gitignore").write_text(PROVIDER + "\n")
        provider = self.checkout()
        release = self.root.parent / "release.json"
        release.write_text(json.dumps({"tag_name": TAG, "draft": True, "body": "- Internal note"}))
        self.gazette("generate", "--source", "github", "--release-file", str(release), "--allow-drafts")
        self.assertIn("Internal note", provider.read_text())
        self.assertEqual(self.command("git", "diff", "--cached", "--name-only"), "")
        self.assertEqual(self.command("git", "show", ":" + PROVIDER), "")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")
        with ZipFile(self.zip) as package:
            self.assertEqual(package.read("Atlas/" + PROVIDER), provider.read_bytes())

    def test_mixed_changelog_reaches_the_verified_bigwigs_zip(self):
        provider = self.checkout()
        (self.root / "CHANGELOG.md").write_text(
            "## 1.2.3\n- Library update\n### Added\n- Search\n### Tooling\n- New callback\n"
        )
        self.gazette("generate", "--format-check", "strict", error="CHANGELOG.md:")
        self.assertFalse(provider.exists())
        self.gazette("generate", "--no-optional-dependency")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip", "--no-optional-dependency")
        with ZipFile(self.zip) as package:
            lua = package.read("Atlas/" + PROVIDER).decode()
            self.assertIn("Library update", lua)
            self.assertIn("Tooling · New callback", lua)

    def test_checked_in_provider_can_opt_out(self):
        original = (ROOT / "examples/Basic" / PROVIDER).read_text().replace(
            'version = "1.0.0"', f'version = "{TAG}"'
        )
        (self.root / PROVIDER).write_text(original)
        provider = self.checkout()
        self.gazette("validate", PROVIDER, "--no-optional-dependency")
        output = self.pack()
        self.assertNotIn("[addon-gazette]", output)
        self.assertEqual(provider.read_text(), original)
        self.gazette("verify-zip", ".release/*.zip")

    def test_flavor_only_checkout_needs_a_package_name_in_metadata(self):
        self.checkout(meta=None)
        self.command("git", "mv", "Atlas.toc", "Atlas_Mainline.toc")
        self.gazette("generate")
        self.gazette("generate")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")
        self.assertEqual((self.root / ".pkgmeta").read_text().count("package-as: Atlas"), 1)

    def test_short_tag_with_sequence_ledger_and_no_pkgmeta(self):
        provider = self.checkout(meta=None, tag="v431.1")
        args = ("generate", "--source", "tag", "--id-strategy", "sequence", "--state", ".ids.json")
        self.gazette(*args, "--init-state")
        original = provider.read_bytes()
        self.gazette(*args)
        self.assertEqual(provider.read_bytes(), original)
        self.assertIn('[addon-gazette]="optionalDependency"', self.pack())
        self.gazette("verify-zip", ".release/*.zip")
        with ZipFile(self.zip) as package:
            self.assertIn(b"## Version: v431.1", package.read("Atlas/Atlas.toc"))
            self.assertEqual(original, package.read("Atlas/" + PROVIDER))

    def test_import_generated_bigwigs_changelog_before_packaging(self):
        provider = self.checkout()
        self.pack("-z")
        self.gazette(
            "generate", "--source", "bigwigs", "--changelog", ".release/Atlas/CHANGELOG.md"
        )
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")
        lua = provider.read_text()
        self.assertIn("Keep map open", lua)
        self.assertNotIn("Internal details", lua)
        self.assertNotIn("Earlier change", lua)
        self.assertNotIn("Full Changelog", lua)

    def test_alpha_and_release_blocks_follow_packager_filters(self):
        toc = TOC.replace(PROVIDER, (
            "#@alpha@\nGazetteProvider.lua\n#@end-alpha@\n"
            "#@non-alpha@\n# GazetteProvider.lua\n#@end-non-alpha@"
        ))
        self.checkout(toc=toc, tag="v1.2.3-alpha1")
        self.gazette("generate", "--source", "tag", "--id-strategy", "sequence",
                     "--state", ".ids.json", "--init-state")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")

    def checkout_with_library(self):
        library = self.root.parent / "Dummy"
        self.command("git", "init", "-q", library)
        (library / "Lib.lua").write_text("local dummy = 1\n")
        self.command("git", "-C", library, "add", "Lib.lua")
        self.command("git", "-C", library, "commit", "-qm", "Library")
        self.checkout(
            f"enable-nolib-creation: yes\nexternals:\n  Libs/Dummy: {library.as_uri()}\n",
            TOC.replace(
                "Main.lua", "#@no-lib-strip@\nLibs\\Dummy\\Lib.lua\n#@end-no-lib-strip@\nMain.lua"
            ),
        )

    def test_normal_and_nolib_archives_have_distinct_manifests(self):
        self.checkout_with_library()
        self.gazette("generate")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")
        with ZipFile(self.zip) as normal, ZipFile(self.release / f"Atlas-{TAG}-nolib.zip") as nolib:
            for package, bundled in ((normal, True), (nolib, False)):
                self.assertEqual("Atlas/Libs/Dummy/Lib.lua" in package.namelist(), bundled)
                self.assertEqual(b"Lib.lua" in package.read("Atlas/Atlas.toc"), bundled)

    def test_move_folders_requires_the_separate_module(self):
        options = self.root / "Options"
        options.mkdir()
        (options / "Atlas_Options.toc").write_text("## Interface: 120107\n")
        self.checkout(
            "move-folders:\n  Atlas/Atlas: Atlas\n  Atlas/Options: Atlas_Options\n",
            folder="Atlas",
        )
        self.gazette("generate")
        self.pack()
        self.gazette("verify-zip", ".release/*.zip")
        with ZipFile(self.zip) as package:
            self.assertIn("Atlas_Options/Atlas_Options.toc", package.namelist())
            self.assertIn("Atlas/" + PROVIDER, package.namelist())
        # A second pass skipping the copy can silently omit the already moved module.
        self.pack("-o", "-c", "-e")
        self.gazette("verify-zip", ".release/*.zip", error="Atlas_Options")

    def install_prototype(self):
        # Patch a temporary copy only. All other tests exercise stock BigWigs.
        sandbox = self.root.parent / "packager"
        sandbox.mkdir()
        self.script = Path(shutil.copy(self.script, sandbox / "release.sh"))
        self.command("git", "-C", sandbox, "apply", ROOT / "docs/bigwigs-pre-upload.patch")
        hook = self.root.parent / "check archives"
        cli = shlex.join([sys.executable, str(ROOT / "tools/gazette"), "verify-zip"])
        hook.write_text(
            "#!/usr/bin/env bash\nset -eu\n"
            '[[ -z "${GH_API_TOKEN:-}${EXAMPLE_SECRET:-}" ]]\n'
            "echo checked >> .calls\n"
            'for file in "$@"; do\n'
            '  echo "$file" >> .calls\n'
            f'  {cli} "$file" --packager bigwigs --tag {TAG}\n'
            "done\n"
        )
        hook.chmod(0o700)
        self.env.update(BIGWIGS_PRE_UPLOAD=str(hook), GH_API_TOKEN="test", EXAMPLE_SECRET="test")
        return hook

    def test_prototype_checks_both_archives_once_without_secrets(self):
        self.checkout_with_library()
        self.gazette("generate")
        self.install_prototype()
        self.pack()
        nolib = self.release / f"Atlas-{TAG}-nolib.zip"
        self.assertEqual(
            (self.root / ".calls").read_text().splitlines(), ["checked", str(self.zip), str(nolib)]
        )

    def test_prototype_ignores_stale_archives_and_fails_closed(self):
        self.checkout()
        self.gazette("generate")
        hook = self.install_prototype()
        self.pack("-s")
        # BigWigs can append the NoLib suffix twice for standalone -s builds.
        standalone, = self.release.glob("*.zip")
        stale = self.release / f"Atlas-{TAG}-nolib.zip"
        if stale != standalone:
            shutil.copyfile(standalone, stale)
        self.pack()
        self.env["archive"] = str(self.zip)
        self.pack("-z")
        self.assertEqual(
            (self.root / ".calls").read_text().splitlines(),
            ["checked", str(standalone), "checked", str(self.zip)],
        )
        hook.write_text("#!/usr/bin/env bash\nexit 9\n")
        self.pack(error="Pre-upload check failed")
        hook.chmod(0o600)
        self.pack(error="absolute path to an executable")
