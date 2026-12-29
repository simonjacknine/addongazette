"""Public compatibility contract for the first release offered on @stable."""
from pathlib import Path
import unittest

from tools.action_contract import contract, compatible, BASELINE

ROOT = Path(__file__).resolve().parents[1]


class ActionContract(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "action.yml").read_text()

    def test_published_defaults_and_outputs(self):
        compatible(contract(self.text), BASELINE)

    def test_detects_breaking_edits_even_on_later_releases(self):
        for before, after in (("  allow-drafts:", "  allow-draft:"),
                              ("default: 'off'", "default: 'strict'"),
                              ("default: auto", "default: 20"),
                              ("  archive-digests:", "  archive-hashes:"),
                              ("required: false", "required: true")):
            with self.subTest(edit=after), self.assertRaises(ValueError):
                compatible(contract(self.text.replace(before, after, 1)), BASELINE)

    def test_future_optional_parameters_are_additive_and_then_protected(self):
        revised = self.text.replace("inputs:", "inputs:\n  new-input:\n    required: false", 1)
        compatible(contract(revised), contract(self.text))
        with self.assertRaisesRegex(ValueError, "new-input"):
            compatible(contract(self.text), contract(revised))
