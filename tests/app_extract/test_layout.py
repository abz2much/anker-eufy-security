"""Which page of the app shows a setting, on made-up screens."""

from __future__ import annotations

import importlib
import json
from typing import Any

import pytest

from .fakes import MODULE, fake_bundle

bundle: Any = importlib.import_module("app_extract.bundle")
layout: Any = importlib.import_module("app_extract.layout")
join: Any = importlib.import_module("gen_models_join")
ExtractError: Any = importlib.import_module("app_extract").ExtractError

SETTINGS = {
    "ledSwitch": "led_on_off",
    "clip": "clip_length",
    "volume": "volume",
    "tone": "alarm_tone",
}
ROUTES = """    const _moduleResult3 = _module(require(dependencyMap[1]));
    items[0] = { name: _module52.NavigationKeys.General, component: _moduleResult3.default };
    items[1] = { name: require(dependencyMap[0]).NavigationKeys.Audio, component: require(dependencyMap[2]).AudioScreen };"""


def _modules(*, routes: str = ROUTES) -> Any:
    general, audio, model = (
        MODULE + name
        for name in ("general_General.tsx", "audio_Audio.tsx", "audio_AudioViewModal.ts")
    )
    other, helper = MODULE + "general_GeneralViewModel.ts", MODULE + "audio_utils.ts"
    screens: dict[str, tuple[str, list[str | None]]] = {
        general: ("x.DMKeys.ledSwitch; x.DMKeys.volume;", []),
        audio: ("x.DMKeys.volume; x.DMKeys.notInTheTable;", [None, model, other, helper]),
        model: ("x.DMKeys.tone", []),
        other: ("x.DMKeys.clip", []),
        helper: ("x.DMKeys.clip", []),
        "node_modules_thing.js": ("x.DMKeys.clip", []),
    }
    deps = [bundle.SETTINGS, general, audio]
    return bundle.parse(fake_bundle(screens, settings=SETTINGS, routes=(routes, deps)))


def _td(default: Any, ident: str = "setting_model_config") -> dict[str, Any]:
    prop = {"identifier": ident, "data_type": {"type": "text", "specs": {"defaultValue": default}}}
    return {"product_code": "T0001", "properties": [prop]}


def test_a_page_resolves_to_its_screen_in_both_forms() -> None:
    assert layout.routes(_modules()) == {
        "General": MODULE + "general_General.tsx",
        "Audio": MODULE + "audio_Audio.tsx",
    }


def test_a_page_whose_screen_is_not_found_is_refused() -> None:
    routes = ROUTES.replace("_moduleResult3.default", "_moduleResult4.default")
    with pytest.raises(ExtractError, match="General"):
        layout.routes(_modules(routes=routes))


def test_a_bundle_without_routes_is_refused() -> None:
    with pytest.raises(ExtractError, match="no page"):
        layout.routes(_modules(routes=""))


def test_a_page_has_the_settings_of_its_screen_and_its_own_view_models() -> None:
    assert layout.pages(_modules()) == {
        "General": {"led_on_off", "volume"},
        "Audio": {"volume", "alarm_tone"},
    }


def test_a_setting_of_two_pages_gets_no_page() -> None:
    tree = layout.tree(layout.pages(_modules()), _td("{}"), ui="rn", gates=[])
    settings: dict[str, dict[str, Any]] = {"led_on_off": {}, "volume": {}}
    join._placement(settings, tree, {}, {})
    assert settings == {"led_on_off": {"page": "General"}, "volume": {}}


def test_positions_come_from_the_thing_description() -> None:
    position = {"SettingsHome": ["led_on_off#A#1", "volume#A#2"]}
    td = _td(json.dumps({"style": {}, "position": position}))
    assert layout.positions(td) == {"setting_model_config": position}
    live = _td(json.dumps({"position": {"Live": ["volume#C#2"]}}), "player_model_config")
    assert layout.positions(live) == {"player_model_config": {"Live": ["volume#C#2"]}}


@pytest.mark.parametrize("default", [None, "", "{}", '{"style": {}}'])
def test_a_model_without_positions_has_none(default: Any) -> None:
    assert layout.positions(_td(default)) == {}
    assert layout.positions({"product_code": "T0001", "properties": []}) == {}


@pytest.mark.parametrize("default", ["{", "[]", '{"position": []}', '{"position": {"Home": "a"}}'])
def test_broken_positions_name_the_model(default: str) -> None:
    with pytest.raises(ExtractError, match="T0001: setting_model_config"):
        layout.positions(_td(default))


def test_shown_lists_the_pages_of_each_setting() -> None:
    shown = layout.shown(layout.pages(_modules()), {"clip_length": ["card"]}, {})
    assert shown["cards"] == {"clip_length": ["card"]}
    assert shown["pages"] == {
        "led_on_off": ["General"],
        "volume": ["Audio", "General"],
        "alarm_tone": ["Audio"],
    }


def test_screens_that_name_no_setting_are_refused() -> None:
    general = MODULE + "general_General.tsx"
    route = "{ name: x.NavigationKeys.General, component: require(dependencyMap[0]).Screen }"
    text = fake_bundle({general: ('x.DMKeys["ledSwitch"]', [])}, routes=(route, [general]))
    with pytest.raises(ExtractError, match="no page names a setting"):
        layout.pages(bundle.parse(text))


def test_a_page_whose_screen_is_not_in_the_bundle_is_refused() -> None:
    modules = _modules()
    del modules[MODULE + "general_General.tsx"]
    with pytest.raises(ExtractError, match="General"):
        layout.pages(modules)


def test_a_carried_page_takes_the_place_of_the_ones_found() -> None:
    found = layout.pages(_modules())
    placed = layout.placed(found, {"volume": "Audio", "led_on_off": None, "new": "General"})
    assert placed == {"General": {"new"}, "Audio": {"volume", "alarm_tone"}}


def test_a_carried_page_the_app_lacks_is_refused() -> None:
    with pytest.raises(ExtractError, match=r"volume.*Elsewhere"):
        layout.placed(layout.pages(_modules()), {"volume": "Elsewhere"})


def test_a_setting_carried_as_shown_nowhere_is_on_no_page() -> None:
    doc = layout.shown(layout.pages(_modules()), {}, {"led_on_off": []})
    assert "led_on_off" not in doc["pages"]
    assert "volume" in doc["pages"]


def test_a_carried_shown_setting_is_shown_on_a_page() -> None:
    doc = layout.shown(layout.pages(_modules()), {}, {"zone": ["settings page"]})
    assert doc["pages"]["zone"] == ["settings page"]
    assert "led_on_off" in doc["pages"]
