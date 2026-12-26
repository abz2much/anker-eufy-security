"""Every carried fact agrees with every model file we ship."""

from __future__ import annotations

import importlib
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .fakes import APP_VERSION, FACTS_FILE

carried: Any = importlib.import_module("app_extract.carried")
join: Any = importlib.import_module("gen_models_join")

MODELS = Path(__file__).resolve().parents[2] / "src/anker_eufy_security/devices/data/models"
FACTS = carried.load(FACTS_FILE, APP_VERSION)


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
        if ident in FACTS.shown and ("shown" in entry) != bool(FACTS.shown[ident])
    ]
    assert wrong == []


def test_the_carried_cards_are_the_shipped_ones() -> None:
    shipped: dict[str, set[bool]] = {}
    for _, versioned, entry in _shipped():
        ident = re.sub(r"__v\d+$", "", versioned)
        shipped.setdefault(ident, set()).add(entry.get("shown") == "card")
    assert {ident for ident, on in shipped.items() if on == {True}} == set(FACTS.cards)


def test_every_carried_label_is_the_shipped_one() -> None:
    wrong = []
    for code, ident, entry in _shipped():
        fact = FACTS.labels.get(ident)
        if fact is None or "labels" not in entry:
            continue
        titles = fact["titles"] | fact["models"].get(code, {})
        wrong += [
            (code, ident, value, title, titles.get(value))
            for value, title in entry["labels"].items()
            if titles.get(value) != title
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


def _rule(rule: str, *kinds: str) -> Iterator[tuple[str, dict[str, Any], Any]]:
    """Every shipped setting of one of ``kinds`` that a carried rule names: where, the
    setting and the rule's value."""
    for code, versioned, entry in _shipped():
        ident = re.sub(r"__v\d+$", "", versioned)
        if ident in FACTS.rules[rule] and entry["kind"] in kinds:
            yield f"{code} {versioned}", entry, FACTS.rules[rule][ident]


def test_the_carried_conditions_are_the_shipped_ones() -> None:
    # The radar zone's own settings get theirs from its rule.
    zone = "detection_radar_sensitivity_"
    shipped = {
        (code, ident, *map(str, entry["applies_when"]), entry.get("page"))
        for code, ident, entry in _shipped()
        if "applies_when" in entry and not ident.startswith(zone)
    }
    assert {
        (code, ident, on, value, gate["page"])
        for code, model in FACTS.models.items()
        for gate in model["gates"]
        for on, value in gate["when"].items()
        for ident in gate["shows"]
    } == shipped


def test_every_carried_choice_is_in_the_shipped_order() -> None:
    wrong = []
    for where, entry, rule in _rule("domains", "enum"):
        code = where.split()[0]
        labels = rule.get("settings_ui", {}).get(FACTS.models[code]["ui"], rule)["labels"]
        if entry["labels"] == labels and [str(v) for v in entry["values"]] != list(labels):
            wrong.append(where)
    assert wrong == []


def test_every_carried_default_is_the_shipped_one() -> None:
    for name, rule in FACTS.rules["defaults"].items():
        shipped = {code for code, ident, e in _shipped() if ident == name and "default" in e}
        assert shipped == set(rule["models"])
        assert {e["default"] for _, ident, e in _shipped() if ident == name} == {rule["value"]}


def test_every_carried_screen_switch_is_a_shipped_switch() -> None:
    found = list(_rule("switch_writes", "bool", "other"))
    assert found
    assert [where for where, entry, _ in found if entry["kind"] != "bool"] == []


def test_no_shipped_setting_offers_a_held_member() -> None:
    found = list(_rule("held_members", "flags"))
    assert found
    assert [where for where, entry, held in found if set(held) & set(entry["flags"])] == []


def test_every_carried_read_only_setting_is_a_shipped_status() -> None:
    found = list(_rule("read_only", "bool", "enum", "other", "range", "string"))
    assert found
    assert [where for where, entry, _ in found if entry["note"] != join.STATUS_NOTE] == []


def test_every_carried_empty_read_is_the_shipped_one() -> None:
    found = list(_rule("read_empty", "enum"))
    assert found
    assert [w for w, entry, rule in found if entry["read"]["map"][""] != rule["value"]] == []


def test_every_carried_warning_is_the_shipped_note() -> None:
    found = [row for row in _rule("advanced", "enum", "string") if row[1]["kind"] == row[2]["kind"]]
    assert found
    assert [w for w, entry, rule in found if entry["note"] != rule["note"]] == []


def test_every_carried_choice_is_the_shipped_one() -> None:
    found = [row for row in _rule("domains", "enum") if "settings_ui" not in row[2]]
    assert {re.sub(r"^\S+ ", "", where) for where, _, _ in found} >= {
        "time_format_set",
        "hb_connect_storage_type",
        "device_recording_type",
    }
    replaced = [row for row in found if row[2]["td"] == "replace"]
    assert [where for where, entry, rule in replaced if entry["labels"] != rule["labels"]] == []
    # Filled in only where the description has no choices of its own.
    filled = {id(rule): rule for _, _, rule in found if rule["td"] == "fill"}
    for key, rule in filled.items():
        assert rule["labels"] in [entry["labels"] for _, entry, row in found if id(row) == key]


def test_the_carried_object_writes_are_the_shipped_objects() -> None:
    shipped = {ident for _, ident, entry in _shipped() if entry["kind"] == "object"}
    assert shipped == set(FACTS.rules["object_writes"])


def test_every_carried_structured_setting_is_shipped_as_one() -> None:
    kinds = ("object", "string", "other")
    found = list(_rule("structured", *kinds, "bool", "enum", "range", "flags"))
    assert {where.split()[1] for where, _, _ in found} == set(FACTS.rules["structured"])
    assert [where for where, entry, _ in found if not entry.get("structured")] == []


def test_every_carried_object_of_a_screen_is_the_one_we_write() -> None:
    # The choice itself is the one member the shipped template leaves open.
    seen = set()
    for where, entry, rule in _rule("screen_values", "enum"):
        for public, sent in rule["values"].items():
            if isinstance(sent, dict) and entry["access"] == "rw":
                params = entry["write"]["params"]
                want = {key: int(public) if params[key] == "$v" else params[key] for key in sent}
                assert sent == want, where
                seen.add(where.split()[1])
    assert seen == {"detection_radar_mode", "watch_view_mode"}


def test_every_carried_screen_value_is_the_one_we_write() -> None:
    found: set[str] = set()
    wrong = []
    for where, entry, rule in _rule("screen_values", "enum"):
        if entry["access"] != "rw":
            continue
        for public, sent in rule["values"].items():
            if public in map(str, entry["values"]) and not isinstance(sent, dict):
                found.add(where.split()[1])
                read = {str(value): raw for raw, value in entry["read"]["map"].items() if raw}
                wrong += [] if read[public] == str(sent) else [(where, public, read[public])]
    assert wrong == []
    assert found == {"device_continuous_recording_time", "timer_for_lights"}


def test_the_carried_meanings_are_the_shipped_ones() -> None:
    shipped = {
        (re.sub(r"__v\d+$", "", ident), entry["meaning"])
        for _, ident, entry in _shipped()
        if "meaning" in entry
    }
    assert {(i, rule["meaning"]) for i, rule in FACTS.rules["meanings"].items()} == shipped


def test_the_carried_member_meanings_are_the_shipped_ones() -> None:
    shipped = {i: entry["flag_meanings"] for _, i, entry in _shipped() if "flag_meanings" in entry}
    assert {i: rule["members"] for i, rule in FACTS.rules["flag_meanings"].items()} == shipped


def test_the_carried_radar_zone_is_the_shipped_one() -> None:
    ((mode, rule),) = FACTS.rules["radar_zones"].items()
    zones = {
        (ident, entry["applies_when"][0], json.dumps(entry["labels"]))
        for _, ident, entry in _shipped()
        if "zone" in (entry.get("read") or {}) and ident != mode
    }
    labels = json.dumps(rule["labels"])
    angles = {f"{rule['advanced']}_angle_{letter}" for letter in "abcdefgh"}
    assert zones == {(ident, mode, labels) for ident in {rule["standard"], *angles}}


def test_every_choice_of_a_screen_that_differs_per_settings_ui_is_the_shipped_one() -> None:
    rule = FACTS.rules["domains"]["watch_view_mode"]
    shipped = {
        code: entry["labels"] for code, ident, entry in _shipped() if ident == "watch_view_mode"
    }
    for code, labels in shipped.items():
        ui = FACTS.models[code]["ui"]
        assert labels == rule["settings_ui"].get(ui, rule)["labels"], code


def test_a_carried_range_is_a_shipped_one() -> None:
    rule = FACTS.rules["domains"]["device_chime_hb_ring_volume"]
    bounds = [
        (entry["min"], entry["max"], entry["step"])
        for _, ident, entry in _shipped()
        if ident == "device_chime_hb_ring_volume"
    ]
    assert (rule["min"], rule["max"], rule["step"]) in bounds


def test_every_carried_bool_switch_is_a_shipped_switch() -> None:
    kinds = ("bool", "enum", "other", "string")
    found = [row for row in _rule("bool_switches", *kinds) if row[1]["access"] == "rw"]
    assert {where.split()[1] for where, _, _ in found} == {
        "microphone_on_off",
        "spotlight_switch",
    }
    assert [where for where, entry, _ in found if entry["kind"] != "bool"] == []


def test_every_carried_raw_value_is_the_one_we_write() -> None:
    settings = {(code, ident): entry for code, ident, entry in _shipped()}
    sent = {
        (code, ident): raw
        for ident, rule in FACTS.rules["param_values"].items()
        for code, raw in rule["models"].items()
    }
    assert set(sent) == {("T8910", "sensor_motion_detection_sensitivity_level")}
    for key, raw in sent.items():
        assert settings[key]["write"]["params"]["value"]["$map"] == raw
