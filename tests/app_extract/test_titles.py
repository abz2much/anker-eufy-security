"""The carried titles and layout facts, and the checks they get against the app."""

from __future__ import annotations

import dataclasses
import importlib
import json
from pathlib import Path
from typing import Any

import pytest

from .fakes import APP_VERSION, FACTS_FILE, edited

carried: Any = importlib.import_module("app_extract.carried")
layout: Any = importlib.import_module("app_extract.layout")
join: Any = importlib.import_module("gen_models_join")
ExtractError: Any = importlib.import_module("app_extract").ExtractError

MODELS = Path(__file__).resolve().parents[2] / "src/anker_eufy_security/devices/data/models"
FACTS = carried.load(FACTS_FILE, APP_VERSION)


def _gated(**edit: Any) -> dict[str, Any]:
    """A native model's fact with one gate, changed by ``edit``."""
    gate = {"when": {"power_manager_mode": "3"}, "shows": ["video_clip_length"], "page": "Page"}
    return {"ui": "native", "gates": [gate | edit], "titles": {}}


def _english() -> frozenset[str]:
    """Every carried title that is said to be in the app's English texts, in capitals."""
    rows = [
        *FACTS.titles.values(),
        *(t for m in FACTS.models.values() for t in m["titles"].values()),
    ]
    return frozenset(row["title"].upper() for row in rows if row.get("in_bundle", True))


def test_a_carried_title_is_checked_against_the_app_in_any_case() -> None:
    doc = carried.titles_doc(FACTS, _english())
    assert doc["titles"]["led_on_off"] == {"title": "Status LED"}
    assert doc["native_models"]["T8420"]["spotlight_status"] == {"title": "Enable floodlights"}


def test_a_title_the_app_no_longer_has_is_refused() -> None:
    with pytest.raises(ExtractError, match=r"led_on_off.*Status LED"):
        carried.titles_doc(FACTS, _english() - {"STATUS LED"})


def test_every_title_the_app_lacks_is_listed() -> None:
    with pytest.raises(ExtractError) as err:
        carried.titles_doc(FACTS, _english() - {"STATUS LED", "MICROPHONE"})
    assert len(err.value.causes) == 2


def test_a_title_known_to_be_elsewhere_needs_no_text(tmp_path: Path) -> None:
    facts = edited(
        tmp_path,
        ("titles", "led_on_off", lambda e: e["value"].update(title="Elsewhere", in_bundle=False)),
    )
    doc = carried.titles_doc(carried.load(facts, APP_VERSION), _english())
    assert doc["titles"]["led_on_off"] == {"title": "Elsewhere"}


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("titles", "led_on_off", {"title": ""}),
        ("titles", "led_on_off", "Status LED"),
        ("models", "T8420", {"ui": "other", "gates": [], "titles": {}}),
        ("models", "T8420", {"ui": "native", "titles": {}}),
        ("titles", "led_on_off", {"title": "Elsewhere", "in_bundle": None}),
        ("models", "T8420", {"ui": "native", "gates": [{"when": None}], "titles": {}}),
        ("models", "T8420", _gated(when="power_manager_mode")),
        ("models", "T8420", _gated(when={"power_manager_mode": 3})),
        ("models", "T8420", _gated(shows="abc")),
        ("models", "T8420", _gated(shows=[])),
        ("models", "T8420", _gated(page=5)),
        ("cards", "device_name", "card"),
        ("pages", "view_mode", 5),
        ("shown", "timezone_set", "page"),
        ("labels", "nightvision_type_new", {"titles": {"100": ""}, "models": {}}),
        ("labels", "nightvision_type_new", {"titles": {}, "models": {"T0001": ["Off"]}}),
        ("labels", "nightvision_type_new", {"titles": {"100": "Off"}}),
        ("structured", "spotlight_schedule_config", {}),
        ("variants", "nightvision_type", {}),
        ("units", "video_clip_length", {"page": None}),
        ("switches", "camera_on_off", {"on": "1", "off": "0"}),
    ],
)
def test_a_layout_fact_of_another_shape_is_refused(
    tmp_path: Path, section: str, key: str, value: Any
) -> None:
    facts = edited(tmp_path, (section, key, lambda e: e.update(value=value)))
    with pytest.raises(ExtractError, match=key):
        carried.load(facts, APP_VERSION)


@pytest.mark.parametrize("code", sorted(FACTS.models))
def test_the_carried_titles_are_the_ones_we_ship(code: str) -> None:
    doc = carried.titles_doc(FACTS, _english())
    model = FACTS.models[code]
    rn = model["ui"] == "rn"
    shipped = json.loads((MODELS / f"{code}.json").read_text(encoding="utf-8"))["settings"]
    settings = {k: {"kind": e["kind"]} for k, e in shipped.items()}
    own = doc["models" if rn else "native_models"].get(code, {})
    join._variants(code, settings, doc, {})
    join._names(code, settings, own, doc["titles"] if rn else {}, {})
    want = {k: e["name"] for k, e in shipped.items() if "name" in e}
    assert {k: e["name"] for k, e in settings.items() if "name" in e} == want


def test_a_gate_sets_the_value_and_page_we_ship() -> None:
    td = {
        "product_code": "T8170",
        "properties": [
            {
                "identifier": "power_manager_mode",
                "data_type": {"specs": {"eunmList": [{"value": "3", "desc": "made up"}]}},
            }
        ],
    }
    tree = layout.tree({}, td, ui="rn", gates=FACTS.models["T8170"]["gates"])
    settings: dict[str, dict[str, Any]] = {"power_manager_mode": {}, "video_clip_length": {}}
    pages = join._gates("T8170", settings, tree, {})
    assert settings["video_clip_length"] == {"applies_when": ["power_manager_mode", 3]}
    assert pages["video_clip_length"] == "CustomizeRecording"


def test_a_gate_on_a_value_the_model_lacks_is_refused() -> None:
    td = {"product_code": "T8170", "properties": []}
    with pytest.raises(ExtractError, match="T8170: gate on power_manager_mode"):
        layout.tree({}, td, ui="rn", gates=FACTS.models["T8170"]["gates"])


def test_the_generator_takes_every_carried_rule() -> None:
    doc = carried.titles_doc(FACTS, _english())
    assert join.switches("T8420", doc) == {
        "camera_on_off": {True: "1", False: "0"},
        "device_on_off": {True: "0", False: "1"},
        "microphone_on_off": {True: True, False: False},
        "spotlight_switch": {True: True, False: False},
    }
    assert join.screen_values("T8420", doc)["timer_for_lights"]["4"] == 900
    assert set(join.object_writes("T8420", doc)) == set(FACTS.rules["object_writes"])
    assert join.screen_switches("T8010", doc) == {
        "notification_alarm_delay_value": {True: 1, False: 0}
    }
    td = {
        "properties": [{"identifier": "hb_connect_nas_storage_type", "data_type": {"type": "int"}}]
    }
    (prop,) = join.apply_domains("T8170", td, doc, {})["properties"]
    assert [row["desc"] for row in prop["data_type"]["specs"]["eunmList"]] == [
        "Only Events",
        "Continuous Recording and Events",
    ]
    settings: dict[str, dict[str, Any]] = {
        "set_alarm_type": {"kind": "enum"},
        "video_clip_length": {"kind": "range"},
    }
    join._excluded("T8420", settings, doc, {})
    join._units("T8420", settings, doc, {}, rn=False)
    assert settings == {"video_clip_length": {"kind": "range", "unit": "s"}}


def test_the_generator_applies_the_carried_homebase_rules() -> None:
    doc = carried.titles_doc(FACTS, _english())
    settings: dict[str, dict[str, Any]] = {
        "working_mode_value": {"kind": "enum", "values": [0, 1], "read": {"map": {"": 1}}},
        "hb_keypad_is_password_set": {"kind": "bool", "access": "rw", "write": {"cmd": 1}},
        "switching_notification": {"kind": "flags", "flags": {"0": 64, "7": 512}},
    }
    join._read_empty("T8010", settings, doc, {})
    join._advanced(settings, doc, {})
    join._read_only(settings, doc, {})
    join.hold_members("T8010", settings, doc, {})
    mode = settings["working_mode_value"]
    assert (mode["read"]["map"][""], mode["advanced"]) == (0, True)
    assert "Wi-Fi range" in mode["note"]
    assert settings["hb_keypad_is_password_set"] == {
        "kind": "bool",
        "access": "ro",
        "note": join.STATUS_NOTE,
    }
    assert settings["switching_notification"]["flags"] == {"0": 64}


def test_the_carried_variants_hold_on_every_shipped_model() -> None:
    doc = carried.titles_doc(FACTS, _english())
    for path in sorted(MODELS.glob("T*.json")):
        shipped = json.loads(path.read_text(encoding="utf-8")).get("settings", {})
        settings = {k: {"kind": e["kind"]} for k, e in shipped.items()}
        join._variants(path.stem, settings, doc, {})
        for ident in doc["variants"].keys() & settings.keys():
            found = settings[ident].get("variant_of")
            assert found == shipped[ident].get("variant_of"), f"{path.stem} {ident}"


def test_a_model_s_own_option_title_wins() -> None:
    fact = {"titles": {"0": "Off", "1": "On"}, "models": {"T0001": {"1": "Always"}}}
    doc = carried.labels_doc(dataclasses.replace(FACTS, labels={"mode": fact}), ["T0001", "T0002"])
    td = {
        "properties": [
            {
                "identifier": "mode",
                "data_type": {"specs": {"eunmList": [{"value": "0"}, {"value": "1"}]}},
            }
        ]
    }
    labels = {}
    for code in ("T0001", "T0002"):
        settings: dict[str, dict[str, Any]] = {"mode": {"kind": "enum"}}
        join._labels(code, settings, td, doc[code], {})
        labels[code] = settings["mode"]["labels"]
    assert labels == {"T0001": {"0": "Off", "1": "Always"}, "T0002": {"0": "Off", "1": "On"}}


def test_a_model_whose_screens_are_unproven_gets_no_titles() -> None:
    model = {"ui": "unproven", "gates": [], "titles": {}}
    facts = dataclasses.replace(FACTS, models={"T0001": model})
    doc = carried.titles_doc(facts, _english())
    assert "T0001" not in doc["models"]
    assert layout.tree({}, {}, ui="unproven", gates=[])["settings_ui"] == "native"


def test_the_t8200_shows_the_resolution_titles_of_the_t8202() -> None:
    # eufy now gives it the T8202's three choices; the common titles name other sizes.
    doc = carried.labels_doc(FACTS, ["T8200", "T8202"])
    rows = {
        code: {row["ui"]: row["app"] for row in doc[code]["record_resolution"]}
        for code in ("T8200", "T8202")
    }
    assert rows["T8200"] == rows["T8202"]
    assert rows["T8200"]["2"] == "Full HD(1600*1200)"
