"""Compatibility with stored values from the original single-language release."""

import json
from pathlib import Path

NAMES = json.loads((Path(__file__).parent / "locale/de/legacy.json").read_text())
ORIGINAL = {value: key for key, value in NAMES.items()}


def canonical(value):
    return NAMES.get(value, value)
