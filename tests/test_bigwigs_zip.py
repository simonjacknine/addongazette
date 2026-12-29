"""Packaged manifests are checked independently for every BigWigs build."""

import hashlib
import io
import tempfile
import unittest
import warnings
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from tools.bigwigs_zip import toc_folder, verify_archives

SOURCE = Path(__file__).resolve().parents[1] / "examples/Localized/GazetteProvider.lua"
TOC = "## Interface: 120107\n## Version: 1.0.0\nGazetteProvider.lua\n"


class BigWigsZip(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.provider = self.root / "GazetteProvider.lua"
        self.provider.write_bytes(SOURCE.read_bytes())
        self.archive = self.root / "Atlas-1.0.0.zip"

    def package(self, entries, path=None):
        with zipfile.ZipFile(path or self.archive, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, value in entries:
                archive.writestr(name, value)

    def verify(self, path=None, **options):
        inputs = {
            "folder": "Atlas",
            "relative_provider": "GazetteProvider.lua",
            "expected_provider": self.provider,
            "expected_version": "1.0.0",
        }
        with redirect_stdout(io.StringIO()) as output:
            result = verify_archives(path or self.archive, **(inputs | options))
        for filename, digest in result.items():
            self.assertEqual(digest, hashlib.sha256(Path(filename).read_bytes()).hexdigest())
            self.assertIn(f"{filename} · sha256:{digest}", output.getvalue())
        return result

    def test_toc_name_inference(self):
        for suffix in ("Mainline", "Classic", "Vanilla", "BCC", "TBC", "Wrath",
                       "WOTLKC", "Cata", "Mists", "Camelot"):
            for separator in "_-":
                self.assertEqual(toc_folder(f"!Atlas_Core{separator}{suffix}.toc"), "!Atlas_Core")
        self.assertEqual(toc_folder("MyAddon.toc"), "MyAddon")
        for bad in ("A/B.toc", ".toc", "MyAddon.lua", "Bad Name.toc", "A"*129 + ".toc"):
            self.assertIsNone(toc_folder(bad))

    def test_main_and_nolib_have_different_final_tocs(self):
        folders = [("Atlas/", ""), ("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                   ("Atlas_Options/Atlas_Options.toc", "## Interface: 120107\nOptions.lua\n")]
        embedded = "#@no-lib-strip@\nLibs\\Stub.lua\n#@end-no-lib-strip@\n"
        self.package(folders + [("Atlas/Atlas.toc", TOC + embedded),
                                ("Atlas/Libs/Stub.lua", "-- stub")])
        nolib = self.root / "Atlas-1.0.0-nolib.zip"
        self.package(folders + [("Atlas/Atlas.toc", TOC)], nolib)
        args = {"required_folders": ["Atlas_Options"]}
        digests = self.verify(self.root / "*.zip", **args)
        self.assertEqual(set(digests), {str(self.archive), str(nolib)})
        self.package(folders[:2] + [("Atlas/Atlas.toc", TOC)], nolib)
        with self.assertRaisesRegex(ValueError, "nolib.zip.*Atlas_Options"):
            self.verify(self.root / "*.zip", **args)

    def test_split_tocs_with_nested_provider_and_no_fallback(self):
        toc = TOC.replace("GazetteProvider.lua", "Core\\News.lua")
        entries = [
            ("Atlas/Core/News.lua", self.provider.read_bytes()),
            ("Atlas/Atlas_Mainline.toc", toc),
            ("Atlas/Atlas-Camelot.toc", "\ufeff" + toc.replace("120107", "16001").replace("\n", "\r\n")),
        ]
        self.package(entries)
        self.verify(relative_provider="Core/News.lua", expected_version=None, locales=["enUS", "deDE"])
        for bad in (toc.replace("1.0.0", "1.0.1"), "## Version: 1.0.0\n"):
            self.package(entries[:-1] + [("Atlas/Atlas-Camelot.toc", bad)])
            with self.assertRaisesRegex(ValueError, "Atlas-Camelot.toc"):
                self.verify(relative_provider="Core/News.lua")

    def test_explicit_folder_ending_in_flavor_suffix(self):
        self.package([("Atlas_Classic/GazetteProvider.lua", self.provider.read_bytes()),
                      ("Atlas_Classic/Atlas_Classic.toc", TOC)])
        self.verify(folder="Atlas_Classic")

    def test_exact_filename_with_brackets(self):
        archive = self.root / "Atlas [retail].zip"
        self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                      ("Atlas/Atlas.toc", TOC)], archive)
        self.assertEqual(list(self.verify(archive)), [str(archive)])

    def test_generic_manifest_does_not_hide_ambiguous_flavors(self):
        for alias in ("Atlas/Atlas-Camelot.toc", "Atlas/atlas_Mists.toc"):
            self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                          ("Atlas/Atlas.toc", TOC), ("Atlas/Atlas_Camelot.toc", TOC), (alias, TOC)])
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "Ambiguous|casing"):
                self.verify()

    def test_missing_and_modified_files_are_not_silently_skipped(self):
        with self.assertRaisesRegex(ValueError, "No ZIP matched"):
            self.verify(self.root / "*.zip")
        self.package([("Atlas/Atlas.toc", TOC)])
        with self.assertRaisesRegex(ValueError, "Missing Atlas/GazetteProvider.lua"):
            self.verify()
        self.package([("Atlas/Atlas.toc", TOC), ("Atlas/GazetteProvider.lua", "error('not trusted')")])
        with self.assertRaisesRegex(ValueError, "ZIP differs"):
            self.verify()
        self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                      ("Atlas/Other.toc", TOC), ("Atlas/Libs/Atlas.toc", TOC)])
        with self.assertRaisesRegex(ValueError, "Missing packaged TOC"):
            self.verify()

    def test_semantic_validation_uses_trusted_provider_for_every_locale(self):
        self.provider.write_text(SOURCE.read_text().replace(
            'version="1.0.0"', 'version=locale=="deDE" and "1.0.1" or "1.0.0"'
        ))
        self.package([("Atlas/Atlas.toc", TOC), ("Atlas/GazetteProvider.lua", self.provider.read_bytes())])
        self.verify()
        with self.assertRaisesRegex(ValueError, "deDE.*currentVersion"):
            self.verify(locales=["enUS", "deDE"])
        with self.assertRaisesRegex(ValueError, "currentVersion"):
            self.verify(expected_version="v1.0.0")
        self.provider.write_text(SOURCE.read_text().replace('id=1', 'id=locale=="deDE" and 2 or 1'))
        self.package([("Atlas/Atlas.toc", TOC), ("Atlas/GazetteProvider.lua", self.provider.read_bytes())])
        with self.assertRaisesRegex(ValueError, "deDE.*currentReleaseId"):
            self.verify(locales=["enUS", "deDE"])

    def test_each_manifest_must_load_once_with_an_exact_version(self):
        for bad in (
            TOC.replace("1.0.0", "v1.0.0"), TOC + "## Version: 1.0.0\n",
            TOC.replace("## Version: 1.0.0", ""), TOC.replace("1.0.0", "@project-version@"),
            TOC + "GazetteProvider.lua\n", TOC + ".\\gazetteprovider.lua\n",
            TOC + "GazetteProvider.lua [AllowLoadGameType standard]\n",
            TOC.replace("GazetteProvider.lua", "# comment\u2028GazetteProvider.lua"),
            TOC.replace("GazetteProvider.lua", "# truncated\x00\nGazetteProvider.lua"),
        ):
            self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                          ("Atlas/Atlas.toc", TOC), ("Atlas/Atlas_Mists.toc", bad)])
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Atlas_Mists.toc"):
                self.verify()

    def test_require_usable_interface_in_main_and_required_module_manifests(self):
        main = TOC.replace("120107", "11509, 20506, 50504, 16001, 120107")
        module = "## Interface: 120107\n"
        args = {"required_folders": ["Atlas_Options"]}
        for toc, options in (
            (main, module),
            (main.replace("## Interface:", "# Interface:"), module),
            (main, ""),
            (main, "## Interface: @interface-version@\n"),
        ):
            self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                          ("Atlas/Atlas.toc", toc), ("Atlas_Options/Atlas_Options.toc", options)])
            if (toc, options) == (main, module):
                self.verify(**args)
            else:
                with self.subTest(toc=toc, options=options), self.assertRaisesRegex(ValueError, "Interface"):
                    self.verify(**args)

    def test_duplicate_paths_case_aliases_and_links(self):
        # ZipInfo's constructor normalizes backslashes on Windows. Set the
        # raw member name after construction so the reader sees the bad path.
        backslash = zipfile.ZipInfo()
        backslash.filename = "Atlas\\Foo.lua"
        link = zipfile.ZipInfo("Atlas/link")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        for bad in ("Atlas/GazetteProvider.lua", "Atlas/Atlas.toc", "Atlas/Gazetteprovider.lua",
                    "atlas/Main.lua", "Atlas/../Atlas/GazetteProvider.lua", backslash,
                    "/tmp/Main.lua", "Atlas/GazetteProvider.lua/Script.lua", link):
            with self.subTest(bad=bad), warnings.catch_warnings():
                warnings.filterwarnings("ignore", "Duplicate name")
                self.package([("Atlas/GazetteProvider.lua", self.provider.read_bytes()),
                              ("Atlas/Atlas.toc", TOC), (bad, "extra")])
                with self.assertRaisesRegex(ValueError, "Duplicate|Ambiguous|Unsafe"):
                    self.verify()
