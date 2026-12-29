"""New downloads use @stable without loosening unrelated dependency pins."""
from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
GAZETTE = "simonjacknine/addongazette@"


class WorkflowTemplates(unittest.TestCase):
    def test_examples_are_valid_and_use_existing_inputs(self):
        manifest = yaml.safe_load((ROOT / "action.yml").read_text())
        paths = list((ROOT / "docs").glob("provider-*.yml"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            with self.subTest(path=path.name):
                jobs = yaml.safe_load(path.read_text())["jobs"]
                steps = [step for job in jobs.values() for step in job["steps"] if "uses" in step]
                self.assertTrue(any(step["uses"].startswith(GAZETTE) for step in steps))
                for step in steps:
                    if step["uses"].startswith(GAZETTE):
                        self.assertEqual(step["uses"], GAZETTE + "stable")
                        self.assertFalse(set(step.get("with", {})) - manifest["inputs"].keys())
                    else:
                        self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")

    def test_documented_gazette_steps_are_consistent(self):
        for path in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
            for ref in re.findall(r"^\s*(?:-\s+)?uses: simonjacknine/addongazette@(\S+)", path.read_text(), re.M):
                self.assertEqual(ref, "stable", path.name)
