import json
import unittest
from urllib.parse import parse_qs, urlsplit

from tools.registration import outputs


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "GAZETTE_MODE": "verify-zip",
            "GAZETTE_DIRECTORY": "true",
            "GAZETTE_PROJECT_ID": "1849454",
            "GITHUB_REPOSITORY": "owner/demo",
            "GAZETTE_CALLER": "owner/demo",
            "GAZETTE_PRIVATE": "false",
            "GAZETTE_VISIBILITY": "public",
            "GITHUB_REF_TYPE": "tag",
            "GITHUB_REF_NAME": "v1.1.5-hotfix",
        }

    def fields(self):
        url = urlsplit(outputs(self.env)["directory-url"])
        self.assertEqual(
            (url.scheme, url.netloc, url.path),
            ("https", "github.com", "/simonjacknine/addongazette/issues/new"),
        )
        return parse_qs(url.query)

    def test_explicit_and_unsubmitted(self):
        self.assertEqual(outputs({}), {})
        self.assertEqual(outputs({"GAZETTE_PROJECT_ID": "1849454"}), {})
        fields = self.fields()
        self.assertEqual(fields["template"], ["directory.yml"])
        self.assertEqual(fields["project"], ["https://www.curseforge.com/projects/1849454"])
        self.assertEqual(
            fields["release"], ["https://github.com/owner/demo/releases/tag/v1.1.5-hotfix"]
        )
        self.env["GITHUB_REF_TYPE"] = "branch"
        self.assertNotIn("release", self.fields())
        self.env.update(GAZETTE_TAG="v1+build")
        self.assertEqual(
            self.fields()["release"], ["https://github.com/owner/demo/releases/tag/v1%2Bbuild"]
        )
        self.env["GAZETTE_TAG"] = "tag\nkey=value"
        self.assertNotIn("release", self.fields())

    def test_only_prefill_the_verified_public_caller(self):
        base = self.env
        for key, value in (
            ("GAZETTE_PRIVATE", "true"), ("GAZETTE_PRIVATE", "False"),
            ("GAZETTE_VISIBILITY", "internal"), ("GAZETTE_VISIBILITY", "private"),
            ("GAZETTE_CALLER", "other/fork"), ("GAZETTE_ALLOW_DRAFTS", "true"),
            ("GAZETTE_REPO", "other/private"), ("GAZETTE_REPO", "owner/demo"),
            ("GAZETTE_PRIVATE", None), ("GAZETTE_VISIBILITY", None),
            ("GAZETTE_CALLER", None), ("GITHUB_REPOSITORY", None),
        ):
            with self.subTest(key=key, value=value):
                self.env = base.copy()
                if value is None:
                    self.env.pop(key)
                else:
                    self.env[key] = value
                self.assertEqual(set(self.fields()), {"template", "title", "project"})

    def test_invalid_inputs_and_optional_relation(self):
        for key, value in (
            ("GAZETTE_DIRECTORY", "yes"),
            ("GAZETTE_MODE", "preview"),
            ("GAZETTE_PROJECT_ID", "0"),
            ("GAZETTE_PROJECT_ID", ""),
            ("GAZETTE_PROJECT_ID", "1\nline"),
            ("GAZETTE_SLUG", "x/y"),
        ):
            with self.assertRaises(ValueError):
                outputs({**self.env, key: value})
        result = outputs({"GAZETTE_SLUG": "example-slug"})
        self.assertEqual(list(result), ["curseforge-relation"])
        self.assertEqual(
            json.loads(result["curseforge-relation"]),
            {"slug": "example-slug", "type": "optionalDependency"},
        )

    def test_default_relation_and_opt_out_are_independent_of_directory(self):
        for mode in ("generate", "validate", "verify-zip"):
            data = outputs({"GAZETTE_MODE": mode})
            self.assertEqual(set(data), {"curseforge-relation"})
            self.assertEqual(json.loads(data["curseforge-relation"]),
                             {"slug": "addon-gazette", "type": "optionalDependency"})
        self.assertEqual(outputs({"GAZETTE_MODE": "preview"}), {})
        self.assertEqual(outputs({"GAZETTE_MODE": "validate", "GAZETTE_NAME": "AddonGazette"}), {})
        self.assertEqual(set(outputs(dict(self.env, GAZETTE_DEPENDENCY="false"))), {"directory-url"})
        with self.assertRaisesRegex(ValueError, "optional-dependency"):
            outputs(dict(self.env, GAZETTE_DEPENDENCY="0"))
