"""The app facts we carry agree with what the library ships."""

from __future__ import annotations

import dataclasses
import importlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from anker_eufy_security.devices import _lock_routes_data as lock_data
from anker_eufy_security.devices import _station_config_data as station_data
from anker_eufy_security.p2p import messages
from tests.devices import routing_input

from .fakes import APP_VERSION, FACTS_FILE, edited

carried: Any = importlib.import_module("app_extract.carried")
routing: Any = importlib.import_module("gen_models_routing")
ExtractError: Any = importlib.import_module("app_extract").ExtractError

MODELS = Path(__file__).resolve().parents[2] / "src/anker_eufy_security/devices/data/models"
NATIVE = {"T8420", "T8420X", "T8422", "T8423", "T8424", "T90E0"}
"""The models whose shipped writes include a native settings screen's."""
CALLER = messages.JSON_TEXT_CALLER_CHANNEL_CMDS
LISTS = json.dumps({key: [] for key in json.loads(FACTS_FILE.read_text(encoding="utf-8"))})
"""A facts file whose sections are lists."""
FACTS = carried.load(FACTS_FILE, APP_VERSION)
TITLE = next(iter(json.loads(FACTS_FILE.read_text(encoding="utf-8"))["titles"]))
"""A setting title: a fact the extractor checks against the app."""


def _carry(fact: dict[str, Any]) -> None:
    fact["carried_from"] = fact.pop("app_version")


def shipped_templates() -> Iterator[tuple[str, str, Any]]:
    """Every write template of our model files: model, setting kind, template."""
    for path in sorted(MODELS.glob("*.json")):
        for setting in json.loads(path.read_text(encoding="utf-8")).get("settings", {}).values():
            contexts = [c["entry"] for c in setting.get("contexts", ())]
            for entry in (setting, *contexts):
                kind = entry.get("kind", setting["kind"])
                for template in (entry.get("write"), *(entry.get("write_table") or {}).values()):
                    if template is not None:
                        yield path.stem, kind, template


def test_the_facts_give_back_every_write_we_ship() -> None:
    doc = carried.routing_doc(FACTS, routing_input.FORMS | {"wrap_1700": {1700}}, CALLER)
    routes = routing.parse(doc)
    assert routing.drift(routes) == []
    count = 0
    for code, kind, template in shipped_templates():
        native = code in NATIVE
        found = routing.route(template, routes, native_screens=native, kind=kind)
        assert found.template == template, code
        count += 1
    assert count > 4000


def test_the_carried_values_are_the_ones_we_ship() -> None:
    config = FACTS.remote_config
    assert config["template_version"] == station_data.REMOTE_CONFIG_TEMPLATE
    assert (
        config["entries"]["hb3_support_cross_tracking"]
        == (station_data.MIN_FIRMWARE["T8030"]["cross_camera"])
    )
    hkdf = lock_data.LOCK_ROUTES["T8502"][0][4]
    assert hkdf == (
        config["entries"]["esl_support_hkdf_8502_version"],
        config["entries"]["esl_support_hkdf_8502_wifi_version"],
    )


def test_a_command_without_a_general_fact_is_unproven() -> None:
    doc = carried.routing_doc(FACTS, routing_input.FORMS, CALLER)
    assert {1402, 1408}.issubset(doc["unproven"])
    assert not {1215, 1224, 1271, 1350}.intersection(doc["unproven"])


@pytest.mark.parametrize(
    ("edit", "cause"),
    [
        (lambda e: e.pop("source"), "1215"),
        (lambda e: e.update(source="docs/no-such-file.md"), "no-such-file"),
        (lambda e: e.update(app_version=APP_VERSION), "1215"),
    ],
)
def test_a_fact_that_is_not_confirmed_is_refused(tmp_path: Path, edit: Any, cause: str) -> None:
    with pytest.raises(ExtractError, match=cause):
        carried.load(edited(tmp_path, ("request_cases", "1215", edit)), APP_VERSION)


def test_a_checked_fact_of_another_app_version_is_refused(tmp_path: Path) -> None:
    facts = edited(tmp_path, ("titles", TITLE, lambda e: e.update(app_version="6.0.0")))
    with pytest.raises(ExtractError, match=f"titles {TITLE}: confirmed for app 6.0.0"):
        carried.load(facts, APP_VERSION)


def test_a_fact_the_app_does_not_show_holds_for_a_new_app_version() -> None:
    with pytest.raises(ExtractError) as err:
        carried.load(FACTS_FILE, "99.0.0")
    assert {cause.split()[1] for cause in err.value.causes} == {"titles", "pages"}


@pytest.mark.parametrize(
    ("section", "key"), [("titles", TITLE), ("pages", "ai_card_feature_switch")]
)
def test_a_fact_the_extractor_checks_is_not_carried(tmp_path: Path, section: str, key: str) -> None:
    with pytest.raises(ExtractError, match=f"{section} {key}: the extractor checks it"):
        carried.load(edited(tmp_path, (section, key, _carry)), APP_VERSION)


def test_every_unconfirmed_fact_is_listed(tmp_path: Path) -> None:
    facts = edited(
        tmp_path,
        ("request_cases", "1215", lambda e: e.pop("source")),
        ("titles", TITLE, lambda e: e.update(app_version="6.0.0")),
    )
    with pytest.raises(ExtractError) as err:
        carried.load(facts, APP_VERSION)
    assert "1215" in str(err.value)
    assert TITLE in str(err.value)


@pytest.mark.parametrize("text", ["{", "[]", "{}", LISTS])
def test_a_facts_file_of_another_shape_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "facts.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ExtractError, match=r"facts\.json"):
        carried.load(path, APP_VERSION)


@pytest.mark.parametrize("cmd", [1350, 1700])
def test_a_wrapper_without_its_fact_is_unproven(cmd: int) -> None:
    cases = {key: case for key, case in FACTS.cases.items() if key != str(cmd)}
    forms = routing_input.FORMS | {"wrap_1700": {1700}}
    doc = carried.routing_doc(dataclasses.replace(FACTS, cases=cases), forms, CALLER)
    assert cmd in doc["unproven"]
    with pytest.raises(routing.GeneratorError, match=str(cmd)):
        routing.route(
            {"cmd": cmd, "subCmd": 6012, "params": {}}, routing.parse(doc), native_screens=False
        )


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("remote_config", "template_version", None),
        ("remote_config", "hb3_support_cross_tracking", None),
        ("request_cases", "1215", {"sent": "true", "msgType": None, "reader": "string"}),
        ("request_cases", "1215", "string"),
        ("screen_senders", "1408", [{"sent": "true"}]),
        ("switch_writes", "notification_alarm_delay_value", {"on": 1, "off": 0}),
        ("held_members", "switching_notification", []),
        ("held_members", "switching_notification", "7"),
        ("read_only", "hb_keypad_is_password_set", {}),
        ("defaults", "watch_view_mode", {"source": "the screen shows it", "value": 12}),
        ("read_empty", "working_mode_value", {"source": "the screen shows Standard"}),
        ("advanced", "working_mode_value", {"kind": "enum"}),
        ("chimes", "T8023", {"volume_max": "26", "repeater": False}),
        ("chimes", "T8023", {"volume_max": 26}),
        ("products", "T8113", {"constant": "CAMERA2C"}),
        (
            "products",
            "T8113",
            {"constant": "", "device_type": None, "station": False, "no_view_mode": False},
        ),
        (
            "products",
            "T8113",
            {"constant": None, "device_type": "8", "station": False, "no_view_mode": False},
        ),
    ],
)
def test_a_fact_with_a_value_of_another_shape_is_refused(
    tmp_path: Path, section: str, key: str, value: Any
) -> None:
    facts = edited(tmp_path, (section, key, lambda e: e.update(value=value)))
    with pytest.raises(ExtractError, match=key):
        carried.load(facts, APP_VERSION)


def test_a_missing_remote_config_entry_is_refused(tmp_path: Path) -> None:
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    del facts["remote_config"]["hb3_support_cross_tracking"]
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(facts), encoding="utf-8")
    with pytest.raises(ExtractError, match="hb3_support_cross_tracking"):
        carried.load(path, APP_VERSION)


def test_a_command_carried_as_not_sent_has_no_route_outside_a_native_screen() -> None:
    doc = carried.routing_doc(FACTS, routing_input.FORMS | {"wrap_1700": {1700}}, CALLER)
    assert 1404 not in doc["unproven"]
    assert "1404" not in doc["executor"]["cases"]
    template = {"cmd": 1404, "params": {"schedules": "$v"}}
    routes = routing.parse(doc)
    assert routing.route(template, routes, native_screens=False).template is None


def test_a_product_fact_for_a_longer_code_is_refused(tmp_path: Path) -> None:
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    facts["products"]["T8110E"] = facts["products"]["T8113"]
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(facts), encoding="utf-8")
    with pytest.raises(ExtractError, match="T8110E"):
        carried.load(path, APP_VERSION)
