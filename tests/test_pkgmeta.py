import tempfile
import unittest
from pathlib import Path

from tools.pkgmeta import PkgMeta


class PackageMetaTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name)
        self.path = self.root / ".pkgmeta"

    def read(self, text):
        self.path.write_bytes(text.encode())
        return PkgMeta(self.root)

    def test_create_in_memory_only_and_opt_out(self):
        meta = PkgMeta(self.root)
        self.assertEqual(meta.path, self.path)
        self.assertEqual(meta.text, "")
        self.assertIsNone(meta.package)
        self.assertIsNone(meta.changelog)
        self.assertEqual(meta.moves, {})
        self.assertEqual(meta.update("Notes.lua", False), "plain-copy:\n  - Notes.lua\n")
        self.assertIn("optional-dependencies:\n  - addon-gazette\n", meta.update("Notes.lua"))
        self.assertFalse(self.path.exists())

    def test_packager_precedence_and_custom_path(self):
        fallback = self.root / "pkgmeta.yaml"
        fallback.write_text("package-as: Other\nmanual-changelog: NOTES.md\n")
        self.assertEqual(PkgMeta(self.root).package, "Other")
        self.assertEqual(PkgMeta(self.root).changelog, "NOTES.md")
        self.assertEqual(self.read("package-as: Main\n").package, "Main")
        self.assertEqual(PkgMeta(self.root, Path("pkgmeta.yaml")).package, "Other")
        self.assertEqual(PkgMeta(self.root, fallback).path, fallback)
        with self.assertRaisesRegex(ValueError, "missing"):
            PkgMeta(self.root, Path("not-here.yaml"))

    def test_preserve_project_metadata_indentation_and_newlines(self):
        raw = (
            "package-as: 'Main'\n"
            "move-folders:\n    Main/Addon: Main\n    Main/Addon/Options: Main_Options\n"
            'manual-changelog:\n    filename: "Notes/My Notes.md"\n    markup-type: markdown\n'
            "externals:\n    Libs/Stub:\n        url: https://example.org/stub\n"
            "        tag: latest\n"
            "optional-dependencies: # links\n    - library\n"
            "# Do not translate\nplain-copy:\n  - Data\n"
            "enable-nolib-creation: yes"
        )
        meta = self.read(raw.replace("\n", "\r\n"))
        self.assertEqual(meta.package, "Main")
        self.assertEqual(meta.changelog, "Notes/My Notes.md")
        self.assertEqual(meta.moves, {"Main/Addon": "Main", "Main/Addon/Options": "Main_Options"})
        expected = raw.replace("    - library", "    - library\n    - addon-gazette")
        expected = expected.replace("  - Data", "  - Data\n  - Addon/GazetteProvider.lua")
        patched = meta.update("Addon/GazetteProvider.lua")
        self.assertEqual(patched, expected.replace("\n", "\r\n"))
        self.assertEqual(meta.text.encode(), self.path.read_bytes())
        self.assertEqual(self.read(patched).update("Addon/GazetteProvider.lua"), patched)

    def test_no_duplicates_or_removal_of_authored_relation(self):
        for pattern in ("Addon", "Addon/*", '"*.lua"', "'Addon/Notes.lua'"):
            with self.subTest(pattern=pattern):
                raw = f'optional-dependencies:\n  - "Addon-Gazette"\nplain-copy:\n  - {pattern}'
                meta = self.read(raw)
                self.assertEqual(meta.update("Addon/Notes.lua"), raw)
                self.assertEqual(meta.update("Addon/Notes.lua", False), raw)

    def test_keep_comment_examples_and_fall_back_to_an_effective_plain_copy_entry(self):
        raw = (
            'ignore:\n  # README files\n  - "*.txt"\n  - Notes.lua # literal text\n'
            "plain-copy:\n  - '*.lua'   # contains markers\n"
            "optional-dependencies:\n  # already present\n  - another-addon"
        )
        meta = self.read(raw)
        actual = meta.update("Notes.lua")
        expected = raw.replace("# contains markers\n", "# contains markers\n  - Notes.lua\n")
        self.assertEqual(actual, expected + "\n  - addon-gazette")
        self.assertEqual(self.read(actual).update("Notes.lua"), actual)

    def test_bigwigs_cannot_read_comments_after_quoted_patterns_or_dependency_slugs(self):
        for section, entry in (
            ("ignore", '"*.txt"   # README files'),
            ("plain-copy", '"*.lua"   # contains markers'),
            ("plain-copy", '"Data" '),
            ("ignore", 'README.md # skip "docs"'),
            ("optional-dependencies", "another-addon # already present"),
            ("required-dependencies", '"example" # required'),
            ("embedded-libraries", "lib-example "),
        ):
            raw = f"{section}:\n  - {entry}\n"
            with self.subTest(section=section, entry=entry):
                with self.assertRaisesRegex(ValueError, "comments.*own line"):
                    self.read(raw).update("Notes.lua")
                self.assertEqual(self.path.read_text(), raw)

    def test_ignore_takes_priority(self):
        for pattern in ("Addon", "Addon/*", '"*.lua"', "Addon/N?tes.lua"):
            with self.subTest(pattern=pattern):
                meta = self.read(f"ignore:\n  - {pattern}\nplain-copy:\n  - Addon/Notes.lua\n")
                self.assertTrue(meta.ignored("Addon/Notes.lua"))
                with self.assertRaisesRegex(ValueError, "ignore"):
                    meta.update("Addon/Notes.lua")

    def test_conflicting_relations_require_review(self):
        for line in (
            "required-dependencies:\n  - addon-gazette",
            "embedded-libraries:\n  - ADDON-GAZETTE",
            "tools-used:\n  - addon-gazette",
            "externals:\n  Libs/Gazette:\n    curse-slug: addon-gazette",
            "externals:\n  Libs/Gazette: https://repos.curseforge.com/wow/addon-gazette/trunk",
        ):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "addon-gazette"):
                self.read(line).update("Notes.lua")

    def test_unsupported_syntax_does_not_get_silently_rewritten(self):
        for text in (
            "optional-dependencies: [other]",
            "plain-copy:\n  - Other.lua\nplain-copy:\n  - Third.lua",
            "optional-dependencies:\n\t- other",
            "optional-dependencies:\n- other",
            "optional-dependencies:\n  other: wrong",
            "  optional-dependencies:\n    - other",
            "optional-dependencies:\n  - addon-gazette # ignored by packager",
            "plain-copy:\n  - Other.lua\n    - Nested.lua",
            "move-folders: {Main/UI: UI}",
            "move-folders:\n  Main/UI: ../unsafe",
            "manual-changelog:\n  markup-type: markdown",
            "manual-changelog: ../CHANGELOG.md",
            "package-as: ../Main",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.read(text).update("Notes.lua")

    def test_refuse_unsafe_metadata_and_provider_paths(self):
        sub = self.root / "sub"
        sub.mkdir()
        (self.root / "shortcut").symlink_to(sub, target_is_directory=True)
        (sub / "meta").write_text("package-as: Main")
        for path in (self.root.parent / "meta", "../config", "shortcut/meta", "sub"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                PkgMeta(self.root, Path(path))
        meta = PkgMeta(self.root)
        for name in ("../Notes.lua", "/x.lua", ".hidden/x.lua", "a\n- b", "a/../b", "*.lua"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                meta.update(name)
        self.path.symlink_to(sub / "meta")
        with self.assertRaisesRegex(ValueError, "symlink"):
            PkgMeta(self.root)
