"""Exercise opt-in GitHub draft handling without network access or live notes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


CLI = Path(__file__).resolve().parents[1] / "tools/gazette"
CANARY = "DRAFT_ONLY_4936"


class DraftPrivacy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.provider = self.root / "GazetteProvider.lua"
        self.ledger = self.root / "ledger.json"
        self.summary = self.root / "summary"
        self.outputs = self.root / "outputs"
        self.release = self.root / "release.json"
        self.repo = "owner/atlas"
        self.env = dict(PATH=os.environ["PATH"], HOME=temp.name, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", PYTHONUTF8="1")
        if os.name == "nt":
            self.env["SystemRoot"] = os.environ["SystemRoot"]
        self.write_release()

    def write_release(self, *, draft=True, notes="- " + CANARY):
        data = {"tag_name": "v1.2.3", "draft": draft, "body": notes}
        self.release.write_text(json.dumps({"release": data}))

    def generate(self, mode, *args, visibility=None, error=None):
        env = self.env.copy()
        if visibility is not None:
            env.update(GITHUB_ACTIONS="true", GITHUB_REPOSITORY=self.repo, GAZETTE_CALLER=self.repo,
                       GAZETTE_VISIBILITY=visibility, GAZETTE_PRIVATE=str(visibility == "private").lower(),
                       GITHUB_STEP_SUMMARY=str(self.summary))
            args = (*args, "--github-output", self.outputs)
        result = subprocess.run(
            [sys.executable, CLI, mode, "--source", "github", "--allow-drafts",
             "--release-file", self.release, "--tag", "v1.2.3", *args],
            env=env, cwd=self.root, timeout=30, capture_output=True, text=True,
        )
        self.assertNotIn(CANARY, result.stdout + result.stderr)
        for path in (self.summary, self.outputs):
            if path.exists():
                self.assertNotIn(CANARY, path.read_text())
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_preview_and_dry_run_never_print_draft_content(self):
        self.assertEqual(self.generate("preview").stdout, "")
        self.generate("preview", visibility="public")
        self.generate("generate", "--dry-run", visibility="private")
        self.assertNotIn("<pre>", self.summary.read_text())
        self.assertIn("Content withheld", self.summary.read_text())
        self.assertIn("release-id=1002003", self.outputs.read_text())
        self.assertEqual(self.outputs.read_text().splitlines().count("draft=true"), 2)
        self.assertFalse(self.provider.exists())
        previous = self.root / "previous.lua"
        previous.write_text(f'error("{CANARY}")')
        self.generate("preview", "--previous", previous, "--state", self.ledger, "--init-state",
                      visibility="public", error="withheld")
        self.write_release(notes="- " + CANARY + "\n<!-- unfinished")
        self.generate("preview", visibility="public", error="withheld")

    def test_public_internal_and_unknown_runners_fail_before_writing(self):
        for visibility in ("public", "internal", ""):
            with self.subTest(visibility=visibility):
                self.generate("generate", "--state", self.ledger, "--init-state",
                              visibility=visibility, error="private repository")
        self.env["GITHUB_ACTIONS"] = "true"
        self.generate("generate", error="private repository")
        for path in (self.provider, self.ledger, self.outputs, self.summary):
            self.assertFalse(path.exists())

    def test_private_generation_keeps_draft_out_of_file_and_branch_ledgers(self):
        self.generate("generate", "--state", self.ledger, "--init-state", visibility="private")
        self.assertIn(CANARY, self.provider.read_text())
        self.assertIn("draft=true", self.outputs.read_text().splitlines())
        if os.name != "nt":
            self.assertEqual(self.provider.stat().st_mode & 0o077, 0)
        self.assertFalse(self.ledger.exists())

        def git(*args):
            return subprocess.check_output(["git", *args], env=self.env, cwd=self.root, text=True)

        git("init", "--quiet")
        git("init", "--quiet", "--bare", "remote.git")
        git("remote", "add", "origin", str(self.root / "remote.git"))
        self.generate("generate", "--state-branch", "gazette-state/Atlas", "--init-state",
                      "--id-strategy", "sequence", "--output", "another.lua", visibility="private")
        self.assertEqual(git("ls-remote", "--heads", "origin"), "")

    def test_published_release_with_the_flag_keeps_normal_preview_and_ledger(self):
        self.write_release(draft=False, notes="- Published feature")
        self.generate("preview", visibility="public")
        self.assertIn("Published feature", self.summary.read_text())
        self.generate("generate", "--state", self.ledger, "--init-state", visibility="public")
        self.assertIn("Published feature", self.ledger.read_text())
        self.assertEqual(self.outputs.read_text().splitlines().count("draft=false"), 2)

    def test_release_template_gates_artifact_handoff_on_draft_status(self):
        root = CLI.parents[1]
        action = yaml.safe_load((root / "action.yml").read_text())
        self.assertEqual(action["outputs"]["draft"]["value"], "${{ steps.gazette.outputs.draft }}")
        workflow = yaml.safe_load((root / "docs/provider-release.yml").read_text())
        package = workflow["jobs"]["package"]
        steps = package["steps"]
        ids = {step["id"]: step for step in steps if "id" in step}
        self.assertEqual(ids["generate"]["with"]["allow-drafts"], "${{ inputs.allow-drafts }}")
        self.assertEqual(ids["digest"]["if"], "${{ !inputs.allow-drafts || steps.generate.outputs.draft == 'false' }}")
        self.assertEqual(package["outputs"]["sha256"], "${{ steps.digest.outputs.sha256 }}")
        uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(len(uploads), 3)
        for step in uploads:
            if step["with"]["name"].endswith("-release-notes"):
                self.assertEqual(step["if"], "inputs.source == 'changelog'")
            else:
                self.assertEqual(step["if"], "steps.digest.outputs.sha256 != ''")
