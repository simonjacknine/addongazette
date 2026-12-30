"""Public CLI and release pipeline regression tests. No network or external repos."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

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
        result = subprocess.run(
            [sys.executable, CLI, *args], cwd=self.root, text=True, capture_output=True, timeout=30
        )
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
        flags = ["--toc", self.toc, "--tag", "v1.10.0", "--content-locale", "deDE"]
        preview = self.cli("preview", *flags).stdout
        self.assertFalse(self.output.exists())
        self.assertEqual(preview, self.cli("generate", "--dry-run", *flags).stdout)
        self.cli("generate", *flags)
        self.assertEqual(preview, self.output.read_text())
        self.cli("generate", *flags)
        self.assertEqual(preview, self.output.read_text())
        self.assertIn((ROOT / "LICENSE").read_text().strip(), preview)
        self.assertNotIn("Draft", preview)
        p = self.provider()
        self.assertEqual(
            (p.currentReleaseId, p.currentVersion, p.profile.locale), (1010000, "1.10.0", "deDE")
        )
        rows = p.getReleases(None)
        self.assertEqual((len(rows), rows[1].id, rows[1].lines[1]), (2, 1009009, "Hello world."))
        r = p.getReleases(1009009)[1]
        self.assertEqual(r.date, "2026-12-12")
        self.assertEqual(
            [r.changes[i].type for i in range(1, 7)],
            ["added", "changed", "fixed", "deprecated", "removed", "security"],
        )
        self.assertEqual(r.lines[1], "Neue Kartenfilter für Quests.")
        self.assertEqual(r.lines[2], "Die Suche reagiert schneller.")
        self.assertIn("C:\\Karte", r.lines[3])
        self.assertEqual(r.lines[6], "Prüfen")
        self.cli("validate", self.output, "--toc", self.toc)

    def test_select_tag_and_use_final_toc_spelling(self):
        self.manifest("v1.9.9")
        self.cli("generate", "--toc", self.toc)
        p = self.provider()
        self.assertEqual((p.currentVersion, p.currentReleaseId), ("v1.9.9", 1009009))
        self.assertNotIn("Kartenfilter", self.output.read_text())
        before = self.output.read_bytes()
        self.cli("generate", "--toc", self.toc, "--tag", "v1.10.0", error="TOC version")
        self.assertEqual(before, self.output.read_bytes())

    def test_aliases_preserve_translation_identity_and_ledger(self):
        state = self.root / "state.json"
        es = self.root / "es.md"
        es.write_text(LOG.replace("Hello", "Hola"))
        args = ["--translation", "esES=es.md", "--state", state, "--toc", self.toc]
        result = self.cli("generate", *args, "--init-state")
        self.assertIn("esMX=esES", result.stderr)
        ledger = state.read_bytes()
        aliases = ["--locale-alias", "esMX=esES", "--locale-alias", "enGB=enUS"]
        result = self.cli("generate", *args, *aliases)
        self.assertNotIn("WARNING", result.stderr)
        self.assertEqual(ledger, state.read_bytes())
        self.assertEqual(self.provider("esMX").profile.locale, "esES")
        self.assertEqual(self.provider("esMX").getReleases(None)[1].lines[1], "Hola world.")
        self.assertEqual(self.provider("enGB").profile.locale, "enUS")
        self.assertEqual(self.provider("itIT").profile.locale, "enUS")
        self.assertEqual(self.cli("preview", *args, *aliases).stdout, self.output.read_text())
        for bad in ["esES=enUS", "esMX=enUS", "frFR=esMX", "ptPT=ptBR", "x=esES"]:
            self.cli("generate", *args, *aliases, "--locale-alias", bad, error="alias")
        self.assertEqual(ledger, state.read_bytes())

    def test_drafts_and_hotfix_tags_keep_original_source_identity(self):
        event = self.root / "release.json"
        tag = "v1.10.0-hotfix"
        release = {"draft": True, "tag_name": tag, "body": "headline: Patch day\n### Fixed\n- Done"}
        args = ["--source", "github", "--release-file", event, "--tag", tag, "--toc", self.toc]
        event.write_text(json.dumps({"release": release}))
        self.cli("preview", *args, error="TOC version")
        args.append("--tag-suffix=-hotfix")
        self.cli("preview", *args, error="draft")
        with patch.dict(os.environ, GITHUB_ACTIONS=""):
            result = self.cli("generate", *args, "--allow-drafts")
        self.assertIn("unpublished", result.stderr)
        p = self.provider()
        self.assertEqual((p.currentVersion, p.currentReleaseId), ("1.10.0", 1010000))
        self.assertEqual(p.getReleases(None)[1].headline, "Patch day")
        for value in [None, "true", 1]:
            event.write_text(json.dumps(dict(release, draft=value)))
            self.cli("preview", *args, "--allow-drafts", error="draft")
        event.write_text(json.dumps(dict(release, tag_name="v1.10.0")))
        self.cli("preview", *args, "--allow-drafts", error="exactly")
        self.cli("preview", "--allow-drafts", error="require --source github")

    def test_normalization_rejects_ambiguous_changelog_and_other_suffixes(self):
        flags = ["--tag", "v1.10.0-hotfix", "--toc", self.toc, "--tag-suffix=-hotfix"]
        self.cli("preview", *flags)
        self.log.write_text(LOG.replace("1.10.0", "1.10.0-hotfix"))
        self.cli("preview", *flags)
        self.log.write_text(self.log.read_text() + "\n## 1.10.0\n- Duplicate")
        self.cli("preview", *flags, error="duplicate version")
        self.cli("preview", *flags, "--tag", "v1.10.0-beta", error="tag suffix")
        self.cli("preview", *flags, "--tag-suffix=.*", error="literal tag suffix")

    def test_bad_sources_and_edited_providers_are_protected(self):
        for text, reason in [
            ("## 1.0.0\n- One\n## [v1.0.0]\n- Two", "duplicate"),
            ("## 1.0.0\n### Tools\n- " + "x" * 2048, "CHANGELOG.md:3"),
            ("## 1.0.0\n### Added", "empty"),
            ("## 1.0.0\n- A", "not found"),
            ("## 1.0.0-beta.1\n- Beta", "numeric"),
            ("## 1.1000.0\n- Too big", "numeric"),
            ("## 0.0.0\n- Zero", "numeric"),
            ("## 1.0.0\n- " + "ä" * 1025, "2048"),
        ]:
            with self.subTest(reason=reason):
                self.log.write_text(text)
                extra = ["--tag", "1.1.0"] if reason == "not found" else []
                self.cli("generate", *extra, error=reason)
                self.assertFalse(self.output.exists())
        self.log.write_text(LOG)
        self.output.write_text("-- handwritten")
        self.cli("generate", error="overwrite")
        self.assertEqual(self.output.read_text(), "-- handwritten")

    def test_real_changelog(self):
        self.cli("generate", "--changelog", ROOT / "CHANGELOG.md")
        p = self.provider()
        releases = p.getReleases(None)
        self.assertEqual(p.schemaVersion, 1.1)
        self.assertGreaterEqual(p.currentReleaseId, 1001001)
        self.assertTrue({1000000, 1001000, 1001001} <= {row.id for row in releases.values()})
        self.assertEqual(len(p.getReleases(1000000)), len(releases) - 1)
        self.assertTrue(all(row.date and row.changes for row in releases.values()))
        published = (ROOT / "CHANGELOG.md").read_text().split("## [", 2)[2]
        self.assertEqual(
            sum(len(row.lines) for row in releases.values()),
            sum(line.startswith("- ") for line in published.splitlines()),
        )

    def test_sequence_translation_and_unchanged_rebuild(self):
        state = self.root / "gazette.json"
        fr = self.root / "fr.md"
        self.log.write_text(LOG.replace("1.10.0", "1.10.0-beta.1"))
        fr.write_text(self.log.read_text().replace("Kartenfilter", "Cartes"))
        args = [
            "--id-strategy",
            "sequence",
            "--state",
            state,
            "--content-locale",
            "deDE",
            "--translation",
            f"frFR={fr}",
            "--name",
            "Atlas",
        ]
        self.cli("generate", *args, error="init-state")
        self.cli("generate", *args, "--init-state", "--dry-run")
        self.assertFalse(state.exists())
        self.cli("generate", *args, "--init-state")
        before = (state.read_bytes(), self.output.read_bytes())
        self.cli("generate", *args)
        self.assertEqual(before, (state.read_bytes(), self.output.read_bytes()))
        self.assertEqual(self.provider().currentReleaseId, 2)
        self.assertEqual(self.provider("frFR").currentVersion, "1.10.0-beta.1")
        self.assertIn("Cartes", self.provider("frFR").getReleases(1)[1].lines[1])
        self.assertEqual(self.provider("enUS").profile.locale, "deDE")
        self.assertTrue(self.provider("frFR").profile.refreshLocale)
        fr.write_text(fr.read_text().replace("Cartes", "EDIT"))
        self.cli("generate", *args, error="published")
        self.assertEqual(before, (state.read_bytes(), self.output.read_bytes()))
        fr.write_text("## 1.9.9\n- One")
        self.cli("generate", *args, error="versions")
        state.write_bytes(before[0].replace(b"1.9.9", b"0.9.9"))
        self.cli("generate", *args, error="checksum")

    def test_migrate_preserves_old_ids_text_and_profile(self):
        for variant in ["Basic", "Structured", "Markdown", "ExistingChangelog"]:
            with self.subTest(variant=variant):
                previous = ROOT / "examples" / variant / "GazetteProvider.lua"
                self.log.write_text("## 2.0.0\n### Fixed\n- Next version.")
                output = self.root / (variant + ".lua")
                argv = [
                    "--id-strategy",
                    "sequence",
                    "--state",
                    self.root / (variant + ".json"),
                    "--name",
                    variant,
                    "--output",
                    output,
                ]
                result = self.cli("generate", *argv, "--init-state", "--previous", previous)
                self.assertIn(
                    "installed ID "
                    + str(
                        {"Basic": 2, "Structured": 3, "Markdown": 2, "ExistingChangelog": 121}[
                            variant
                        ]
                    ),
                    result.stderr,
                )
                self.cli("validate", output, "--previous", previous, "--name", variant)
                self.cli("generate", *argv)
                if variant == "Structured":
                    self.assertIn("My Quest Addon", output.read_text())

    def test_legacy_markdown_edit_warns_without_changing_provider_or_ledger(self):
        state = self.root / "state.json"
        previous = ROOT / "examples/Basic/GazetteProvider.lua"
        args = ["--state", state, "--id-strategy", "sequence"]
        self.log.write_text("## 1.0.0\n- Initial Markdown representation")
        self.cli("generate", *args, "--init-state", "--previous", previous)
        self.assertNotIn("WARNING", self.cli("generate", *args).stderr)
        before = (state.read_bytes(), self.output.read_bytes())
        self.log.write_text("## 1.0.0\n- Edited")
        self.assertIn("legacy ID 1 (enUS)", self.cli("generate", *args).stderr)
        self.assertEqual(before, (state.read_bytes(), self.output.read_bytes()))

    def test_limit_keeps_newest_suffix_and_previous_check_stays_strict(self):
        self.log.write_text("".join(f"## 1.0.{i}\n- Entry {i}\n" for i in range(256, -1, -1)))
        self.cli("generate", "--history-limit", "all", error="256")
        result = self.cli("generate")
        self.assertIn("trimmed 1", result.stderr)
        self.assertEqual(len(self.provider().getReleases(None)), 256)
        prior = self.root / "prior.lua"
        prior.write_bytes(self.output.read_bytes())
        self.cli("generate", "--history-limit", "2", "--previous", prior)
        self.assertEqual(len(self.provider().getReleases(None)), 2)
        self.cli("validate", self.output, "--previous", prior, error="published ID")
        self.cli("validate", self.output, "--previous", prior, "--allow-trim")
        self.assertEqual(self.provider().getReleases(None)[1].id, 1000255)

    def test_state_branch_can_be_reused_across_workspaces(self):
        remote = self.root / "remote.git"

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True, stderr=subprocess.STDOUT
            )

        git("init", "--bare", str(remote))
        git("init")
        git("remote", "add", "origin", str(remote))
        args = [
            "--id-strategy",
            "sequence",
            "--state-branch",
            "gazette-state/Atlas",
            "--name",
            "Atlas",
        ]
        with patch.dict(os.environ, GIT_AUTHOR_NAME="Personal", GIT_COMMITTER_NAME="Personal",
                        GIT_AUTHOR_EMAIL="private@example.invalid", GIT_COMMITTER_EMAIL="private@example.invalid"):
            self.cli("generate", *args, "--init-state")
        self.assertIn("gazette-state/Atlas", git("ls-remote", "origin"))
        identity = git("--git-dir", str(remote), "show", "-s", "--format=%an <%ae>%n%cn <%ce>",
                       "gazette-state/Atlas")
        self.assertEqual(identity.splitlines(), [
            "Gazette Release <41898282+github-actions[bot]@users.noreply.github.com>"
        ] * 2)
        self.log.write_text("## 2.0.0-rc\n- New\n" + LOG.removeprefix("# Changelog"))
        self.cli("generate", *args)
        self.assertEqual(self.provider().currentReleaseId, 3)
        self.cli("generate", "--state-branch", "main", error="gazette-state/")

    def test_localized_migration_and_historical_build(self):
        previous = ROOT / "examples/Localized/GazetteProvider.lua"
        de = self.root / "de.md"
        self.log.write_text("## 2.0.0\n- Two\n## 1.0.0\n- One")
        de.write_text("## 2.0.0\n- Zwei\n## 1.0.0\n- Eins")
        args = [
            "--id-strategy",
            "sequence",
            "--state",
            self.root / "state.json",
            "--translation",
            f"deDE={de}",
        ]
        self.cli("generate", *args, "--init-state", "--previous", previous)
        self.assertIn("Questliste", self.provider("deDE").getReleases(None)[1].lines[1])
        self.assertIn("quest list", self.provider("enUS").getReleases(None)[1].lines[1])
        self.assertEqual(self.provider("deDE").getReleases(1)[1].lines[1], "Zwei")
        self.cli("generate", *args, "--tag", "v1.0.0", "--output", "old.lua")
        self.assertNotIn("Zwei", (self.root / "old.lua").read_text())

    def test_stale_writers_cannot_publish_the_same_id(self):
        from tools.history import Store

        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        subprocess.run(["git", "init", "-q", "--bare", "remote.git"], check=True)
        subprocess.run(["git", "init", "-q"], check=True)
        subprocess.run(
            ["git", "remote", "add", "origin", str(self.root / "remote.git")], check=True
        )
        for args in [(self.root / "state.json", None), (None, "gazette-state/Atlas")]:
            first = Store(*args)
            stale = Store(*args)
            first.commit({"entries": [{"id": 42, "version": "alpha"}]})
            with self.assertRaisesRegex(ValueError, "Concurrent|parallel"):
                stale.commit({"entries": [{"id": 42, "version": "beta"}]})
            self.assertIn(b"alpha", Store(*args).before)

    def test_require_final_manifest_and_compare_packaged_bytes(self):
        for version in ["", "## Version: 1.10.0\n## Version: 2.0.0"]:
            self.toc.write_text(version + "\nGazetteProvider.lua\n")
            self.cli("generate", "--toc", self.toc, error="TOC version")
        self.manifest("1.10.0")
        self.cli("generate", "--toc", self.toc)
        archive = self.root / "Atlas.zip"
        for content, error in [
            (None, "exactly once"),
            (b"-- changed", "differs"),
            (self.output.read_bytes(), None),
        ]:
            with zipfile.ZipFile(archive, "w") as package:
                package.write(self.toc, "Atlas/Atlas.toc")
                if content is not None:
                    package.writestr("Atlas/GazetteProvider.lua", content)
            self.cli("verify-zip", archive, "--toc", self.toc, error=error)

    def test_github_event_and_release_bodies(self):
        import json

        event = self.root / "event.json"
        release = {
            "tag_name": "v1.10.0",
            "draft": False,
            "body": "## What's Changed\n* **Hello**\n## New Contributors\n* @someone\n**Full Changelog**: url",
        }
        event.write_text(json.dumps({"release": release}))
        args = ["--source", "github", "--release-file", event, "--tag", "v1.10.0"]
        self.cli("generate", *args, "--toc", self.toc)
        self.assertEqual(self.provider().getReleases(None)[1].lines[1], "Hello")
        self.assertNotIn("@someone", self.output.read_text())
        self.cli("preview", *args, "--tag", "v1.9.9", error="tag")
        event.write_text(json.dumps(dict(release, draft=True)))
        self.cli("preview", *args, error="draft")
        self.log.write_text("### Added\n- Happy")
        result = self.cli("preview", "--source", "notes", "--toc", self.toc)
        self.assertIn("Happy", result.stdout)
        self.cli("preview", "--source", "notes", error="tag")

    def test_annotated_tags_and_explicit_conventional_ranges(self):
        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Tests",
                    "-c",
                    "user.email=test@example.org",
                    "-c",
                    "commit.gpgSign=false",
                    *args,
                ],
                cwd=self.root,
            )

        def commit(title, *extra):
            git("commit", "-q", "--allow-empty", "-m", title, *extra)

        git("init", "-q")
        commit("feat: wrong range")
        git("tag", "v1.0.0")
        commit("feat(map): New pins", "-m", "private body")
        commit("chore: internal")
        commit("miscellaneous message")
        commit("fix: Labels")
        commit("refactor!: Old settings removed")
        commit("feat: Reset settings", "-m", "BREAKING CHANGE: private footer")
        git("tag", "v1.1.0")
        self.cli("preview", "--source", "tag", "--tag", "v1.1.0", error="annotated")
        git("tag", "-a", "v1.2.0", "--cleanup=whitespace", "-m", "### Fixed\n- Public summary")
        tagged = self.cli("preview", "--source", "tag", "--tag", "v1.2.0").stdout
        self.assertIn("Public summary", tagged)
        self.assertIn('"fixed"', tagged)
        self.assertNotIn("Reset settings", tagged)
        args = ["--source", "commits", "--tag", "v1.1.0"]
        self.cli("preview", *args, error="from-tag")
        self.cli("generate", *args, "--from-tag", "v1.0.0")
        changes = self.provider().getReleases(None)[1].changes
        self.assertEqual(len(changes), 4)
        self.assertEqual(
            [changes[i].type for i in range(1, 5)], ["added", "fixed", "important", "important"]
        )
        self.assertEqual(changes[1].text, "New pins")
        for hidden in ["private", "internal", "wrong range", "miscellaneous"]:
            self.assertNotIn(hidden, self.output.read_text())
        self.cli("preview", *args, "--from-tag", "v1.1.0", error="range")
        self.cli("preview", *args, "--from-tag", "v1.1.0~1", error="tag")

    def test_refuse_locale_mismatch_on_migration(self):
        self.log.write_text("## 2.0.0\n- Neu")
        self.cli(
            "generate",
            "--id-strategy",
            "sequence",
            "--state",
            "state.json",
            "--init-state",
            "--previous",
            ROOT / "examples/Structured/GazetteProvider.lua",
            "--content-locale",
            "deDE",
            error="locale",
        )
        self.assertFalse((self.root / "state.json").exists())

    def test_auto_migration_requires_consent_and_an_unambiguous_input(self):
        project = self.root / "Atlas"
        project.mkdir()
        source = project / "GazetteProvider.lua"
        source.write_text('error("do not run")')
        self.cli("migrate", error="--confirm-migration")
        self.assertFalse((self.root / "gazette-migration").exists())
        self.output.write_text("-- more than one candidate")
        self.cli("migrate", "--confirm-migration", error="Expected one")
        self.cli(
            "migrate",
            "--provider",
            source,
            "--name",
            "Atlas",
            "--confirm-migration",
            error="do not run",
        )
        self.assertFalse((self.root / "gazette-migration").exists())

    def test_migrate_detects_translations_and_regions_and_rebuilds(self):
        folder = self.root / "Atlas"
        folder.mkdir()
        toc = folder / "Atlas.toc"
        toc.write_text("## Version: 1.0.0\nGazetteProvider.lua\n")
        example = (ROOT / "examples/Localized/GazetteProvider.lua").read_text()
        source = folder / "GazetteProvider.lua"
        source.write_text(
            example.replace("deDE", "esES").replace(
                "local locale = GetLocale()",
                'local locale = GetLocale()\nif locale == "esMX" then locale = "esES" end',
            )
        )
        original = source.read_bytes()
        summary = self.root / "summary.txt"
        self.cli("migrate", "--confirm-migration", "--github-output", summary)
        self.assertIn("release-id=1", summary.read_text())
        self.assertEqual(source.read_bytes(), original)
        project = self.root / "gazette-migration"
        self.cli("migrate", "--toc", toc, "--confirm-migration", error="already exists")
        workflow = (project / ".github/workflows/provider-generate.yml").read_text()
        self.assertIn("esMX=esES", workflow)
        self.assertIn("esES=CHANGELOG.esES.md", workflow)
        self.assertIn("state: '.gazette/Atlas.json'", workflow)
        self.assertNotIn("init-state", workflow)
        base = project / "CHANGELOG.md"
        es = project / "CHANGELOG.esES.md"
        ledger = project / ".gazette/Atlas.json"
        provider = project / "Atlas/GazetteProvider.lua"
        args = [
            "--name",
            "Atlas",
            "--output",
            provider,
            "--state",
            ledger,
            "--id-strategy",
            "sequence",
            "--changelog",
            base,
            "--translation",
            f"esES={es}",
            "--locale-alias",
            "esMX=esES",
        ]
        before = (ledger.read_bytes(), provider.read_bytes())
        self.assertNotIn("WARNING", self.cli("generate", *args).stderr)
        self.assertEqual(before, (ledger.read_bytes(), provider.read_bytes()))
        self.cli("validate", provider, "--locale", "esMX", "--previous", source, "--name", "Atlas")
        for path in [base, es]:
            path.write_text(
                "## 1.1.0\nheadline: Next release\n### Added\n- New notes\n"
                + path.read_text().removeprefix("# Changelog")
            )
        self.cli("generate", *args)
        self.assertEqual([e["id"] for e in json.loads(ledger.read_text())["entries"]], [1, 2])

    def test_migration_of_older_formats_keeps_every_record(self):
        for name in ("Basic", "Structured", "Markdown", "ExistingChangelog"):
            with self.subTest(name=name):
                folder = ROOT / "examples" / name
                dest = self.root / name
                self.cli(
                    "migrate",
                    "--toc",
                    folder / f"{name}.toc",
                    "--confirm-migration",
                    "--migration-dir",
                    dest,
                )
                self.cli(
                    "validate",
                    dest / name / "GazetteProvider.lua",
                    "--name",
                    name,
                    "--previous",
                    folder / "GazetteProvider.lua",
                )
                if name == "Structured":
                    self.assertIn("headline: Quest filters", (dest / "CHANGELOG.md").read_text())
                if name == "Markdown":
                    self.assertNotIn("- - ", (dest / "CHANGELOG.md").read_text())

    def test_history_byte_budget_and_translations(self):
        small = "## 1.0.1\n- small\n## 1.0.0\n- tiny"
        big = "".join(f"## 1.0.{i}\n" + ("- " + "ö" * 1024 + "\n") * 129 for i in [1, 0])
        self.log.write_text(small)
        (self.root / "de.md").write_text(big)
        args = ["--translation", "deDE=de.md"]
        self.cli("generate", *args, "--history-limit", "all", error="512 KiB")
        self.cli("generate", *args)
        for lang in ["enUS", "deDE"]:
            self.assertEqual(len(self.provider(lang).getReleases(None)), 1)
        self.log.write_text("## 1.0.1\n" + "- a\n" * 193)
        self.cli("preview", error="192")

    def test_yanked_history_is_one_way_and_translations_agree(self):
        old = "## [1.0.0] - 2026-10-10\n### Fixed\n- Original\n"
        self.log.write_text(old)
        local = self.root / "de.md"
        local.write_text(old)
        state = self.root / "history.json"
        flags = ["--translation", "deDE=de.md", "--id-strategy", "sequence", "--state", state]
        self.cli("generate", *flags, "--init-state")
        before = state.read_bytes()
        new = "## [2.0.0] - 2026-12-10\n### Security\n- Update\n" + old
        withdrawn = new.replace("2026-10-10", "2026-10-10 [YANKED]")
        self.log.write_text(withdrawn)
        local.write_text(new)
        self.cli("generate", *flags, error="same [YANKED]")
        local.write_text(withdrawn)
        self.cli("generate", *flags, "--tag", "v1.0.0", error="YANKED")
        self.log.write_text(withdrawn.replace("Original", "edited"))
        self.cli("generate", *flags, error="Changed published notes")
        self.assertEqual(state.read_bytes(), before)
        self.log.write_text(withdrawn)
        self.cli("generate", *flags)
        p = self.provider()
        self.assertEqual(p.currentReleaseId, 2)
        self.assertEqual(p.yankedIds[1], 1)
        self.assertTrue(p.getReleases(None)[1].yanked)
        self.assertEqual(p.getReleases(1)[1].changes[1].type, "security")
        self.cli("generate", *flags, "--history-limit", "1")
        self.assertEqual(len(self.provider().getReleases(None)), 1)
        self.assertEqual(self.provider().yankedIds[1], 1)
        self.cli("generate", *flags, "--output", "complete.lua")
        self.log.write_text(new)
        local.write_text(new)
        self.cli("generate", *flags, error="Cannot restore")
        self.cli("generate", "--changelog", self.log, "--output", "fresh.lua")
        self.log.write_text(withdrawn)
        self.cli("generate", "--tag", "v1.0.0", "--output", "fresh.lua", error="YANKED")

    def test_lint_only_and_format_check_modes(self):
        self.cli("lint", "--strict", "--changelog", ROOT / "examples/CHANGELOG.md")
        self.log.write_text("## 1.2.0\n- Hey")
        self.assertIn("Missing release date", self.cli("lint").stderr)
        self.cli("lint", "--strict", error="linkable")
        self.cli("generate", "--format-check", "strict", error="linkable")
        self.assertFalse(self.output.exists())
        self.assertIn("WARNING", self.cli("preview", "--format-check", "warn").stderr)
        self.assertNotIn("WARNING", self.cli("generate").stderr)
        self.log.write_text("## [Unreleased]\n")
        self.cli("lint", "--strict")
        self.cli("preview", "--format-check", "warn", error="no published releases")

    def test_flexible_history_preserves_custom_notes_and_translations_in_lua(self):
        body = ("## [Unreleased]\n## [1.10.0] - 2026-12-10\n- Sync\n### Added\n- Filter\n"
                "### For addon authors\n- API\n## 1.9.9\n- Earlier\n### Tooling\n- Older")
        self.log.write_text(body)
        local = self.root / "de.md"
        local.write_text(body.replace("For addon authors", "Für Entwickler").replace("Sync", "Abgleich"))
        args = ["--toc", self.toc, "--translation", "deDE=de.md", "--history-limit", "1"]
        result = self.cli("preview", *args, "--format-check", "warn")
        self.assertIn("CHANGELOG.md:4", result.stderr)
        self.assertIn("de.md:6", result.stderr)
        self.assertIn("Für Entwickler", result.stderr)
        self.assertNotIn("WARNING", self.cli("generate", *args).stderr)
        self.assertEqual(self.output.read_text(), result.stdout)
        for locale, first, label in [("deDE", "Abgleich", "Für Entwickler"), ("enUS", "Sync", "For addon authors")]:
            releases = self.provider(locale).getReleases(None)
            self.assertEqual(len(releases), 1)
            self.assertEqual([releases[1].changes[i].type for i in range(1, 4)], ["changed", "added", "changed"])
            self.assertEqual([releases[1].lines[i] for i in range(1, 4)], [first, "Filter", label + " · API"])
        self.cli("validate", self.output, "--toc", self.toc, "--locale", "deDE")
        self.log.write_text(body.replace("## 1.9.9", "## 1.9.9 - 2026-02-31"))
        self.cli("preview", *args, error="invalid YYYY-MM-DD")

    def test_strict_checks_reject_mixed_or_unknown_sections_before_writing(self):
        header = "## [Unreleased]\n## [1.10.0] - 2026-12-10\n"
        for body, line in [("- Sync\n### Changed\n- UI", 4), ("### Tools\n- UI", 3)]:
            with self.subTest(body=body):
                self.log.write_text(header + body)
                problem = f"CHANGELOG.md:{line} ·"
                self.cli("lint", "--strict", error=problem)
                self.cli("generate", "--format-check", "strict", error=problem)
                self.assertFalse(self.output.exists())
                self.assertIn(problem, self.cli("lint").stderr)
                self.assertEqual(self.cli("release-notes", "--tag", "1.10.0").stdout, body + "\n")

    def test_release_notes_cli_and_action_write_only_selected_markdown(self):
        actual = self.cli("release-notes", "--tag", "v1.10.0").stdout
        self.assertIn("**Kartenfilter**", actual)
        self.assertNotIn("Draft", actual)
        self.assertNotIn("Hello", actual)
        self.assertNotIn("[1.10.0]:", actual)
        self.cli("release-notes", "--tag", "v1.10.0", "--output", "CHANGELOG.md", error="exists")
        self.cli("release-notes", "--tag", "v1.9.9-hotfix", "--tag-suffix=-hotfix",
                 "--output", "release.md")
        self.assertEqual((self.root / "release.md").read_text(), "- Hello\n  world.\n")
        self.log.write_text(LOG.replace("2026-12-12", "2026-12-12 [YANKED]"))
        self.cli("release-notes", "--tag", "v1.10.0", error="YANKED")
        self.log.write_text(LOG)
        env = dict(os.environ, GITHUB_ACTION_PATH=str(ROOT), GITHUB_REF_TYPE="tag",
                   GITHUB_REF_NAME="v1.10.0", RUNNER_TEMP=str(self.root), GAZETTE_TAG="",
                   GITHUB_OUTPUT=str(self.root/"action.out"), GAZETTE_CHANGELOG="CHANGELOG.md",
                   GAZETTE_MODE="release-notes", GAZETTE_TOC="", GAZETTE_NAME="", GAZETTE_PREVIOUS="")
        subprocess.run(["bash", ROOT / "tools/action.sh"], env=env, cwd=self.root, check=True)
        path = (self.root/"action.out").read_text().strip().removeprefix("release-notes-path=")
        self.assertEqual(Path(path).read_text(), actual)

    def test_github_import_with_player_and_installation_sections(self):
        event = self.root / "event.json"
        body = ("**Overview.**\n## What’s new\n- **Read** notes.\n## Try it in game\n"
                "Type /demo\n## Install or update\n1. Download\n## For addon developers\nLegacy")
        event.write_text(json.dumps({"tag_name": "v1.2.0", "body": body, "draft": False}))
        self.cli("generate", "--source", "github", "--release-file", event, "--tag", "v1.2.0")
        row = self.provider().getReleases(None)[1]
        self.assertEqual(list(row.lines.values()), ["Overview.", "Read notes."])

    def test_export_and_reimport_preserve_structured_history(self):
        original = (ROOT / "examples/CHANGELOG.md").read_text()
        self.log.write_text(original.replace("2026-11-02", "2026-11-02 [YANKED]"))
        self.cli("generate")
        before = self.output.read_bytes()
        self.cli("export", self.output, "--name", "MyAddon", "--output", "export.md")
        self.assertEqual(before, self.output.read_bytes())
        text = (self.root/"export.md").read_text()
        self.assertIn("[YANKED]", text)
        self.assertIn("## [Unreleased]", text)
        self.assertNotIn("Preview a route", text)
        for label in ["Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"]:
            self.assertIn("### " + label, text)
        self.cli("generate", "--changelog", "export.md", "--output", "another.lua")
        self.assertEqual(before, (self.root/"another.lua").read_bytes())

    def test_api_11_preserves_major_check_in_published_v1_adapters(self):
        old = self.root / "Old.lua"
        current = ROOT / "examples/Basic/GazetteProvider.lua"
        self.assertIn("schemaVersion = 1.1", current.read_text())
        old.write_text(current.read_text().replace(" and (api.apiMinorVersion or 0) >= 1", "")
                       .replace("schemaVersion = 1.1", "schemaVersion = 1"))
        self.cli("validate", old, "--name", "Atlas")
        self.cli("validate", current, "--previous", old, "--name", "Atlas")
        text = self.cli("export", old, "--name", "Atlas").stdout
        self.assertIn("Added saved quest filters.", text)

    def test_legacy_type_spellings_and_withdrawals_are_not_text_edits(self):
        from tools.history import check_legacy, digests
        from contextlib import redirect_stderr
        from io import StringIO

        old = {"enUS": {"changes": [{"type": "new", "text": "Map"}]}}
        current = {"enUS": {"yanked": True, "changes": [{"type": "added", "text": "Map"}]}}
        for digest in ({}, {"markdownSha256": digests(old)}):
            entry = {"id": 13, "notes": old, **digest}
            log = StringIO()
            with redirect_stderr(log):
                check_legacy(entry, current, False)
                self.assertEqual("", log.getvalue())
                check_legacy(entry, {"enUS": {"changes": [{"type": "added", "text": "Edited"}]}}, False)
            self.assertIn("legacy ID 13", log.getvalue())

    def test_export_preserves_original_markdown_body_when_representable(self):
        provider = ROOT / "examples/Markdown/GazetteProvider.lua"
        text = self.cli("export", provider, "--name", "Atlas").stdout
        self.assertIn("### Added\n- Save **favorite routes**", text)
        self.assertIn("### Fixed\n1. The map", text)
        self.log.write_text(text)
        self.cli("generate")
        changes = self.provider().getReleases(None)[1].changes
        self.assertEqual((changes[1].type, changes[3].type), ("added", "fixed"))
