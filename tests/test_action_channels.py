"""Release aliases must never turn a stale event into an unintended downgrade."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import action_channels as channels


class Channels(unittest.TestCase):
    def setUp(self):
        self.releases = {"v1.4.2", "v1.4.10", "v1.5.0-rc.1", "v1", "stable"}

    def test_only_newest_published_tag_per_channel(self):
        self.assertEqual(channels.select("v1.4.10", self.releases), ["stable", "v1"])
        self.assertEqual(channels.select("v1.4.2", self.releases), [])
        self.releases.add("v2.0.0")
        self.assertEqual(channels.select("v1.4.10", self.releases), ["v1"])
        self.assertEqual(channels.select("v2.0.0", self.releases), ["stable", "v2"])
        self.releases.add("v2.0.0-hotfix")
        self.assertEqual(channels.select("v2.0.0", self.releases), [])
        self.assertEqual(channels.select("v2.0.0-hotfix", self.releases), ["stable", "v2"])

    def test_ignore_unpublished_or_invalid_versions(self):
        for tag in ("v1.4.11", "stable", "v1", "v1.04.10", "v1.5.0-rc.1", "v1.4.2\n", "v1.4.1", "main"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                channels.select(tag, self.releases | {"v1.4.1"})

    def test_only_verified_tag_run_for_the_exact_commit(self):
        run = dict(head_branch="v1.4.10", head_sha="a"*40, event="push", conclusion="success")
        self.assertTrue(channels.verified(run, "v1.4.10", "a"*40))
        for change in (dict(head_branch="main"), dict(head_sha="b"*40), dict(event="pull_request"),
                       dict(conclusion="failure"), dict(conclusion="skipped")):
            self.assertFalse(channels.verified(run | change, "v1.4.10", "a"*40))

    def test_branch_collision_and_duplicate_update(self):
        with self.assertRaises(ValueError):
            channels.updates(["stable"], "1"*40, {"refs/heads/stable": "2"*40})
        self.assertEqual(channels.updates(["v1"], "1"*40, {"refs/tags/v1": "1"*40}), {})

    def test_atomic_creation_and_failed_lease_preserve_other_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
            git("init", "--quiet")
            git("init", "--quiet", "--bare", "remote.git")
            git("remote", "add", "origin", str(root / "remote.git"))
            def commit(label):
                git("-c", "user.name=Tests", "-c", "user.email=tests@example.org",
                    "commit", "-q", "--allow-empty", "-m", label)
                return git("rev-parse", "HEAD")
            old = commit("published")
            git("tag", "v1.4.2")
            git("push", "--quiet", "origin", "refs/tags/v1.4.2")
            new = commit("candidate")
            with patch.object(channels, "ROOT", root):
                channels.push(channels.updates(["stable", "v1"], old, {}), old)
                snapshot = channels.refs()
                self.assertEqual(snapshot["refs/tags/stable"], old)
                self.assertEqual(snapshot["refs/tags/v1"], old)
                other = commit("concurrent update")
                git("push", "--quiet", "--force", "origin", other + ":refs/tags/v1")
                with self.assertRaises(subprocess.CalledProcessError):
                    channels.push(channels.updates(["stable", "v1"], new, snapshot), new)
                self.assertEqual(channels.refs()["refs/tags/stable"], old)
                self.assertEqual(git("--git-dir=remote.git", "rev-parse", "refs/tags/v1.4.2"), old)

    def test_alias_push_cannot_create_a_release(self):
        import yaml
        workflows = channels.ROOT / ".github/workflows"
        # The YAML base loader keeps the GitHub 'on' key as text.
        push = yaml.load((workflows / "providers.yml").read_text(), Loader=yaml.BaseLoader)["on"]["push"]
        self.assertEqual(push["tags"], ["v[0-9]+.[0-9]+.[0-9]+", "v[0-9]+.[0-9]+.[0-9]+-hotfix"])
        for name in ("action-channels.yml", "curseforge-publish.yml"):
            triggers = yaml.load((workflows / name).read_text(), Loader=yaml.BaseLoader)["on"]
            self.assertEqual(set(triggers), {"release", "workflow_dispatch"})
            self.assertEqual(triggers["release"]["types"], ["published"])
        with self.assertRaises(ValueError):
            channels.updates(["v1.4.2"], "2"*40, {})

    def test_drafts_prereleases_or_unrelated_events_never_access_tags(self):
        with patch.object(channels, "api") as api:
            for field in ("draft", "prerelease"):
                release = dict(draft=False, prerelease=False, tag_name="v1.4.2")
                release[field] = True
                with self.assertRaises(ValueError):
                    channels.sync("release", {"action": "published", "release": release})
            with self.assertRaises(ValueError):
                channels.sync("push", {})
            api.assert_not_called()

    @patch.object(channels, "distribution", lambda tag, sha: sha)
    def test_rollback_limits_changes_to_affected_channels(self):
        old, bad, newer = "1"*40, "2"*40, "3"*40
        remote = {"refs/tags/v1.4.2": old, "refs/tags/v1.4.10": bad, "refs/tags/v2.0.0": newer,
                  "refs/tags/stable": bad, "refs/tags/v1": bad, "refs/tags/v2": newer}
        rollback = channels.rollback
        self.assertEqual(rollback("v1.4.2", "v1.4.10", remote), ["stable", "v1"])
        remote["refs/tags/stable"] = newer
        self.assertEqual(rollback("v1.4.2", "v1.4.10", remote), ["v1"])
        self.assertEqual(rollback("v1.4.10", "v2.0.0", remote), ["stable"])
        for tag, current in [("v1.4.2", ""), ("v1.4.2", "v1.4.2"), ("v1.4.10", "v1.4.2"),
                             ("v1.4.2", "main"), ("v1.4.2", "v1.5.0")]:
            with self.subTest(tag=tag, current=current), self.assertRaises(ValueError):
                rollback(tag, current, remote)
        remote["refs/tags/v1"] = newer
        with self.assertRaises(ValueError):
            rollback("v1.4.2", "v1.4.10", remote)

    def test_release_then_rollback_in_a_disposable_remote(self):
        import json
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", "-C", root, *args], text=True).strip()

            git("init", "--quiet")
            git("init", "--quiet", "--bare", "remote.git")
            git("remote", "add", "origin", str(root / "remote.git"))
            releases = {}
            (root / ".github/workflows").mkdir(parents=True)
            for tag in ("v1.4.2", "v1.4.10"):
                (root / "action.yml").write_text("name: Gazette " + tag)
                (root / ".github/workflows/internal.yml").write_text("name: Internal " + tag)
                git("add", "action.yml", ".github")
                git("-c", "user.name=Tests", "-c", "user.email=tests@example.org",
                    "commit", "-q", "--allow-empty", "-m", tag)
                git("tag", tag)
                releases[tag] = git("rev-parse", "HEAD")
            git("push", "--quiet", "--tags", "origin")
            old, new = releases.values()
            with patch.object(channels, "ROOT", root):
                past = channels.distribution("v1.4.2", old)
                next_commit = channels.distribution("v1.4.10", new)
                for source, target in [(old, past), (new, next_commit)]:
                    self.assertNotEqual(source, target)
                    self.assertEqual(git("diff", "--name-only", source, target), ".github/workflows/internal.yml")
                    self.assertEqual(git("ls-tree", "--name-only", target), "action.yml")
                    self.assertIn(source, git("log", "-1", "--format=%B", target))
            git("push", "--quiet", "origin", past+":refs/tags/stable", past+":refs/tags/v1")

            def github(path, query):
                if path.startswith("releases?"):
                    return list(releases)
                return [json.dumps(dict(head_branch=tag, head_sha=sha, event="push", conclusion="success"))
                        for tag, sha in releases.items() if path.endswith(sha)]

            output = root / "plan"
            env = dict(GITHUB_REF="refs/heads/main", GITHUB_SHA=new, GITHUB_RUN_ATTEMPT="1",
                       GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY="", APPROVED_PLAN="")

            def run_job(event, data):
                output.write_text("")
                channels.sync(event, data)
                self.assertTrue(output.read_text().startswith("plan="))
                with patch.dict(os.environ, APPROVED_PLAN=output.read_text().strip().split("=")[1]):
                    channels.sync(event, data)

            with patch.object(channels, "ROOT", root), patch.object(channels, "api", github), \
                    patch.object(channels, "check_contract") as check, patch.object(channels, "report"), \
                    patch.dict(os.environ, env):
                publication = dict(action="published", release=dict(tag_name="v1.4.10", draft=False, prerelease=False))
                run_job("release", publication)
                self.assertEqual(channels.refs()["refs/tags/stable"], next_commit)
                self.assertEqual(channels.refs()["refs/tags/v1"], next_commit)
                preview = dict(tag="v1.4.2", expected="v1.4.10", operation="check")
                output.write_text("")
                channels.sync("workflow_dispatch", dict(inputs=preview))
                self.assertFalse(output.read_text())
                self.assertEqual(channels.refs()["refs/tags/stable"], next_commit)
                with patch.dict(os.environ, APPROVED_PLAN="stale"):
                    with self.assertRaisesRegex(ValueError, "reviewed plan"):
                        channels.sync("workflow_dispatch", dict(inputs=preview | dict(operation="rollback")))
                run_job("workflow_dispatch", dict(inputs=preview | dict(operation="rollback")))
                after = channels.refs()
                self.assertEqual(after["refs/tags/stable"], past)
                self.assertEqual(after["refs/tags/v1"], past)
                for tag, sha in releases.items():
                    self.assertEqual(after["refs/tags/"+tag], sha)
                self.assertEqual(check.call_count, 3)
                with patch.dict(os.environ, GITHUB_RUN_ATTEMPT="2"):
                    with self.assertRaisesRegex(ValueError, "fresh manual"):
                        channels.sync("release", publication)
