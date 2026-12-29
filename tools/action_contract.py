"""Check the public Action manifest without running code from a candidate tag."""
import json
from pathlib import Path

import yaml

BASELINE = json.loads((Path(__file__).resolve().parents[1] / "tests/action-v1.4.2.json").read_text())


def contract(text):
    manifest = yaml.safe_load(text)
    defaults = {}
    for key, spec in manifest["inputs"].items():
        if spec.get("required", False) is not False:
            raise ValueError(f"Existing workflows cannot supply a new required input: {key}")
        defaults[key] = spec.get("default")
    return {"defaults": defaults,
            "outputs": [name for name, spec in manifest["outputs"].items() if spec.get("value")]}


def compatible(candidate, previous):
    """Additive optional inputs and outputs are safe. Omission must retain its meaning."""
    for name, default in previous["defaults"].items():
        if name not in candidate["defaults"] or candidate["defaults"][name] != default:
            raise ValueError(f"Missing Action input or changed default: {name}")
    for name in previous["outputs"]:
        if name not in candidate["outputs"]:
            raise ValueError(f"Missing Action output: {name}")
