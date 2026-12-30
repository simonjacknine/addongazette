"""Use only synthetic commits and a disposable local remote."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import maintainer_guard as guard


class LocalIdentity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "--quiet")
        self.git("init", "--quiet", "--bare", "remote.git")
        self.git("remote", "add", "origin", str(self.root / "remote.git"))
        self.git("config", "user.name", guard.NAME)
        self.git("config", "user.email", guard.EMAIL)
        hooks = self.root / ".git/hooks"
        hooks.mkdir(exist_ok=True)
        self.git("config", "core.hooksPath", str(hooks))
        for name in ("pre-push", "pre-commit"):
            path = hooks / name
            shutil.copyfile(guard.__file__, path)
            path.chmod(0o700)

    def git(self, *args, fail=False, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        result = subprocess.run(["git", *args], cwd=self.root, env=clean | env,
                                capture_output=True, text=True, timeout=15)
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(guard.ERROR, result.stderr)
            self.assertNotIn("sensitive", result.stderr + result.stdout)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_commit_and_push_include_both_roles_and_earlier_commits(self):
        commit = ["commit", "--allow-empty", "-q", "-m", "test"]
        self.git(*commit, fail=True, GIT_AUTHOR_EMAIL="sensitive@example.org")
        self.git(*commit, fail=True, GIT_COMMITTER_NAME="sensitive")
        self.git(*commit)
        self.git("push", "origin", "HEAD:refs/heads/main")
        self.git(*commit, "--no-verify", GIT_COMMITTER_EMAIL="sensitive@example.org")
        self.git(*commit)
        self.git("push", "origin", "HEAD:refs/heads/main", fail=True)
        self.git("push", "origin", "HEAD:refs/heads/new", fail=True)

    def test_tag_identity_and_ordinary_tag(self):
        self.git("commit", "--allow-empty", "-qm", "test")
        self.git("tag", "-am", "release", "v1")
        self.git("push", "origin", "v1")
        self.git("tag", "-am", "release", "v2", GIT_COMMITTER_EMAIL="sensitive@example.org")
        self.git("push", "origin", "v2", fail=True)
