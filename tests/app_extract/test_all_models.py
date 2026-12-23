"""Every carried fact agrees with every model file we ship."""

from __future__ import annotations

import importlib
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .fakes import FACTS_FILE

carried: Any = importlib.import_module("app_extract.carried")

MODELS = Path(__file__).resolve().parents[2] / "src/anker_eufy_security/devices/data/models"
FACTS = carried.load(FACTS_FILE, "6.1.40")


def _shipped() -> Iterator[tuple[str, str, dict[str, Any]]]:
    """Every shipped setting: model, identifier, setting."""
    for path in sorted(MODELS.glob("T*.json")):
        settings = json.loads(path.read_text(encoding="utf-8")).get("settings", {})
        for ident, entry in settings.items():
            yield path.stem, ident, entry


def test_every_carried_page_is_the_shipped_one() -> None:
    # A position (its group) or a condition of the model gives the page before a fact does.
    wrong = [
        (code, ident, entry.get("page"))
        for code, ident, entry in _shipped()
        if ident in FACTS.pages
        and not entry.keys() & {"group", "applies_when"}
        and entry.get("page") != FACTS.pages[ident]
    ]
    assert wrong == []


def test_every_carried_shown_setting_is_shown() -> None:
    wrong = [
        (code, ident)
        for code, ident, entry in _shipped()
        if ident in FACTS.shown and "shown" not in entry
    ]
    assert wrong == []


def test_every_carried_label_is_the_shipped_one() -> None:
    wrong = []
    for code, ident, entry in _shipped():
        fact = FACTS.labels.get(ident)
        if fact is None or "labels" not in entry:
            continue
        titles = fact["titles"] | fact["models"].get(code, {})
        wrong += [
            (code, ident, value, title, titles[value])
            for value, title in entry["labels"].items()
            if value in titles and titles[value] != title
        ]
    assert wrong == []


def test_every_carried_unit_is_shipped_and_no_excluded_setting_is() -> None:
    units, excluded = FACTS.rules["units"], FACTS.rules["excluded"]
    wrong = [
        (code, ident, entry.get("unit"))
        for code, versioned, entry in _shipped()
        for ident in [re.sub(r"__v\d+$", "", versioned)]
        if ident in excluded
        or (
            ident in units
            and units[ident]["page"] is None
            and entry.get("unit") != units[ident]["unit"]
        )
    ]
    assert wrong == []
