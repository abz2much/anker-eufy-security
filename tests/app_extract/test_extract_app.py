"""The extractor's command, on a made-up app."""

from __future__ import annotations

import importlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tests.devices import routing_input

from .fakes import (
    APP_VERSION,
    FACTS_FILE,
    MODULE,
    apk,
    chime_modules,
    edited,
    fake_apks,
    fake_bundle,
    fake_library,
    numbered,
)

extract_app: Any = importlib.import_module("extract_app")
write: Any = importlib.import_module("app_extract.write")
bundle: Any = importlib.import_module("app_extract.bundle")
generator: Any = importlib.import_module("gen_models")
routing: Any = importlib.import_module("gen_models_routing")

OUTPUTS = {
    "app_routing.json",
    "firebase_rc_EE.json",
    "hb_capability_config.json",
    "device_configuration.json",
    "time_zone_local.json",
    "lock_routes.json",
    "app_products.json",
}

CONFIG = b'{"Camera": {"parent": ""}, "T8113": {"parent": "Camera"}}'


def good_app(
    folder: Path, *, move: Mapping[int, str] | None = None, config: bytes = CONFIG
) -> Path:
    """An app whose native library has the library's own frame forms, but for ``move``:
    command -> the form it has instead. ``config`` is its device configuration."""
    forms = {name: set(ids) for name, ids in routing_input.FORMS.items()} | {"wrap_1700": {1700}}
    for cmd, form in (move or {}).items():
        for ids in forms.values():
            ids.discard(cmd)
        forms[form].add(cmd)
    files = dict.fromkeys(apk.FILES, b"{}") | {"native": fake_library(numbered(forms))}
    files["device_configuration.json"] = config
    return fake_apks(folder / "apk", files=files)


def test_a_run_writes_inputs_the_generators_accept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    assert extract_app.main(["--apks", str(good_app(tmp_path)), "--out", str(out)]) == 0
    assert {p.name for p in out.iterdir()} == OUTPUTS
    assert routing.drift(routing.load(out / "app_routing.json")) == []
    assert f"{APP_VERSION} (build 33274)" in capsys.readouterr().out


def test_a_moved_command_stops_and_keeps_the_last_good_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    assert extract_app.main(["--apks", str(good_app(tmp_path / "a")), "--out", str(out)]) == 0
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    moved = good_app(tmp_path / "b", move={1250: "ecb_station"})
    assert extract_app.main(["--apks", str(moved), "--out", str(out)]) == 2
    assert "1250" in capsys.readouterr().err
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


def test_every_cause_is_listed_at_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app = good_app(tmp_path, move={1250: "ecb_station"})
    facts = edited(tmp_path, ("request_cases", "1215", lambda e: e.pop("source")))
    out = tmp_path / "out"
    args = ["--apks", str(app), "--facts", str(facts), "--out", str(out)]
    assert extract_app.main(args) == 2
    err = capsys.readouterr().err
    assert "1250" in err
    assert "1215" in err
    assert not out.exists()


def test_two_runs_give_the_same_bytes(tmp_path: Path) -> None:
    app = good_app(tmp_path)
    assert write.build(app, FACTS_FILE, APP_VERSION) == write.build(app, FACTS_FILE, APP_VERSION)


def test_an_output_folder_it_cannot_write_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    out.write_text("a file", encoding="utf-8")
    assert extract_app.main(["--apks", str(good_app(tmp_path)), "--out", str(out)]) == 2
    assert "not written" in capsys.readouterr().err


def test_a_command_added_to_the_1700_wrapper_stops(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = good_app(tmp_path, move={1012: "wrap_1700"})
    assert extract_app.main(["--apks", str(app), "--out", str(tmp_path / "out")]) == 2
    assert "1012" in capsys.readouterr().err


@pytest.mark.parametrize("value", [None, "text", []])
def test_a_screen_form_of_another_shape_is_a_cause(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: Any
) -> None:
    facts = edited(tmp_path, ("screen_forms", "1404", lambda e: e.update(value=value)))
    args = ["--apks", str(good_app(tmp_path)), "--facts", str(facts)]
    assert extract_app.main([*args, "--out", str(tmp_path / "out")]) == 2
    assert "1404" in capsys.readouterr().err


def test_a_save_that_fails_part_way_puts_the_old_files_back(tmp_path: Path) -> None:
    write.save({"a.json": b"old"}, tmp_path)
    (tmp_path / "z.json" / "in the way").mkdir(parents=True)
    with pytest.raises(OSError, match=r"z\.json"):
        write.save({"a.json": b"new", "b.json": b"new", "z.json": b"new"}, tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {"a.json", "z.json"}
    assert (tmp_path / "a.json").read_bytes() == b"old"


def test_a_1700_wrapper_the_app_no_longer_handles_stops(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # As in the real switch, an id it does not handle shares a target with many others.
    forms = {name: set(ids) for name, ids in routing_input.FORMS.items()}
    groups = numbered(forms | {"other": {1800}})
    app = fake_apks(
        tmp_path / "apk",
        files=dict.fromkeys(apk.FILES, b"{}") | {"native": fake_library(groups)},
    )
    assert extract_app.main(["--apks", str(app), "--out", str(tmp_path / "out")]) == 2
    assert "wrap_1700" in capsys.readouterr().err


LAYOUT_OUTPUTS = {
    "app_choice_labels.json",
    "settings_trees.json",
    "app_setting_titles.json",
    "app_shown.json",
    "app_chime_rules.json",
}


def _cache(folder: Path, *codes: str) -> Path:
    """A cache of made-up thing descriptions, one per product code."""
    mode = {"eunmList": [{"value": "3", "desc": "custom"}]}
    for code in codes:
        props = [
            {"identifier": "power_manager_mode", "data_type": {"type": "enum", "specs": mode}},
            {"identifier": "led_on_off", "data_type": {"type": "bool", "specs": {}}},
        ]
        (folder / code).mkdir(parents=True)
        (folder / code / "td.json").write_text(
            json.dumps({"product_code": code, "properties": props}), encoding="utf-8"
        )
    return folder


@pytest.fixture
def screens(monkeypatch: pytest.MonkeyPatch) -> None:
    """The decompiled bundle: one page with one setting, the pages the carried facts name
    and every carried title's text."""
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    rows = [fact["value"] for fact in facts["titles"].values()]
    rows += [row for m in facts["models"].values() for row in m["value"]["titles"].values()]
    named = {fact["value"] for fact in facts["pages"].values()} - {None}
    route = "; ".join(
        f"{{ name: x.NavigationKeys.{page}, component: require(dependencyMap[{at}]).Screen }}"
        for page, at in {"General": 0, **dict.fromkeys(sorted(named), 1)}.items()
    )
    text = fake_bundle(
        {
            MODULE + "general.tsx": ("x.DMKeys.ledSwitch", []),
            MODULE + "other.tsx": ("", []),
            **chime_modules(),
        },
        english={row["title"]: row["title"] for row in rows},
        routes=(route, [MODULE + "general.tsx", MODULE + "other.tsx"]),
    )
    monkeypatch.setattr(bundle, "read", lambda *_: bundle.parse(text))


def test_a_product_the_model_list_lacks_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = b'{"Camera": {"parent": ""}, "T9999": {"parent": "Camera"}, "T8113": {"parent": ""}}'
    out = tmp_path / "out"
    assert (
        extract_app.main(["--apks", str(good_app(tmp_path, config=config)), "--out", str(out)]) == 0
    )
    assert "1 product not in the model list: T9999" in capsys.readouterr().out
    doc = json.loads((out / "app_products.json").read_text(encoding="utf-8"))
    assert doc["source"] == {"app_version": APP_VERSION, "build": 33274}
    assert "T9999" not in doc["products"]


@pytest.mark.parametrize(
    "config", [b"[]", b"{", b"{}", b'{"T9999": 1}', b'{"T9999": {"parent": "T9999"}}']
)
def test_a_device_configuration_of_another_shape_is_a_cause(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], config: bytes
) -> None:
    out = tmp_path / "out"
    assert (
        extract_app.main(["--apks", str(good_app(tmp_path, config=config)), "--out", str(out)]) == 2
    )
    assert "device_configuration.json" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.usefixtures("screens")
def test_a_run_with_a_cache_writes_the_layout_and_titles_too(tmp_path: Path) -> None:
    out, cache = tmp_path / "out", _cache(tmp_path / "things", "T8170", "T8420")
    args = ["--apks", str(good_app(tmp_path)), "--out", str(out), "--cache", str(cache)]
    assert extract_app.main(args) == 0
    assert {p.name for p in out.iterdir()} == OUTPUTS | LAYOUT_OUTPUTS
    docs = {name: json.loads((out / name).read_text(encoding="utf-8")) for name in LAYOUT_OUTPUTS}
    trees = docs["settings_trees.json"]
    assert {code: tree["settings_ui"] for code, tree in trees.items()} == {
        "T8170": "rn",
        "T8420": "native",
    }
    assert trees["T8170"]["gates"][0]["when"] == {"power_manager_mode": "custom"}
    shown = generator.shown_places(docs["app_shown.json"])
    assert (shown["led_on_off"], shown["device_name"]) == ("page", "card")
    assert shown["audio_recording_on_off"] == "page"  # its page is carried
    assert docs["app_setting_titles.json"]["titles"]["led_on_off"] == {"title": "Status LED"}
    options = docs["app_choice_labels.json"]["T8420"]["nightvision_type_new"]
    assert {"ui": "100", "app": "Off"} in options
    assert docs["app_chime_rules.json"]["excluded"] == {"T8215": ["T8028"]}


@pytest.mark.usefixtures("screens")
def test_only_the_named_models_are_read(tmp_path: Path) -> None:
    out, cache = tmp_path / "out", _cache(tmp_path / "things", "T8170", "T0001")
    args = ["--apks", str(good_app(tmp_path)), "--out", str(out), "--cache", str(cache)]
    assert extract_app.main([*args, "--product-code", "T8170"]) == 0
    assert list(json.loads((out / "settings_trees.json").read_text(encoding="utf-8"))) == ["T8170"]


@pytest.mark.usefixtures("screens")
def test_every_model_that_can_not_be_read_is_listed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, cache = tmp_path / "out", _cache(tmp_path / "things", "T0001")
    (cache / "T8420").mkdir()
    (cache / "T8420" / "td.json").write_text("{", encoding="utf-8")
    args = ["--apks", str(good_app(tmp_path)), "--out", str(out), "--cache", str(cache)]
    codes = ["--product-code", "T0001", "--product-code", "T8170", "--product-code", "T8420"]
    assert extract_app.main([*args, *codes]) == 2
    err = capsys.readouterr().err
    assert "T0001: no fact says which settings screens it has" in err
    assert "T8170: no thing description" in err
    assert "T8420: no thing description" in err
    assert not out.exists()


@pytest.mark.usefixtures("screens")
def test_an_empty_cache_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--apks", str(good_app(tmp_path)), "--out", str(tmp_path / "out")]
    assert extract_app.main([*args, "--cache", str(tmp_path)]) == 2
    assert "no thing description" in capsys.readouterr().err


def test_a_bundle_error_and_a_fact_error_are_listed_together(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    facts = edited(tmp_path, ("titles", "led_on_off", lambda e: e.pop("source")))
    out, cache = tmp_path / "out", _cache(tmp_path / "things", "T8170")
    args = ["--apks", str(good_app(tmp_path)), "--facts", str(facts), "--out", str(out)]
    args += ["--cache", str(cache), "--tool", str(tmp_path / "missing")]
    assert extract_app.main(args) == 2
    err = capsys.readouterr().err
    assert "hermes-decomp" in err
    assert "led_on_off" in err
    assert not out.exists()


def test_a_screen_form_keeps_the_order_of_its_members(tmp_path: Path) -> None:
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))["screen_forms"]
    outputs = write.build(good_app(tmp_path), FACTS_FILE, APP_VERSION)
    forms = json.loads(outputs["app_routing.json"])["screens"]["forms"]
    for cmd, fact in facts.items():
        assert json.dumps(forms[cmd]) == json.dumps(fact["value"])


@pytest.mark.usefixtures("screens")
@pytest.mark.parametrize(
    "td",
    [
        [],
        {"properties": None},
        {"properties": ["text"]},
        {
            "properties": [
                {"identifier": "power_manager_mode", "data_type": {"specs": {"eunmList": ["3"]}}}
            ]
        },
    ],
)
def test_a_thing_description_of_another_shape_is_a_cause(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], td: Any
) -> None:
    cache = _cache(tmp_path / "things", "T8170", "T0001")
    (cache / "T8170" / "td.json").write_text(json.dumps(td), encoding="utf-8")
    args = ["--apks", str(good_app(tmp_path)), "--out", str(tmp_path / "out")]
    assert extract_app.main([*args, "--cache", str(cache)]) == 2
    err = capsys.readouterr().err
    assert "T8170" in err
    assert "T0001" in err


def test_a_product_code_without_a_cache_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as err:
        extract_app.main(["--product-code", "T8170"])
    assert err.value.code == 2
    assert "--cache" in capsys.readouterr().err


@pytest.mark.usefixtures("screens")
def test_models_with_unproven_screens_are_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    facts = edited(
        tmp_path,
        (
            "models",
            "T8420",
            lambda e: e.update(value={"ui": "unproven", "gates": [], "titles": {}}),
        ),
    )
    cache = _cache(tmp_path / "things", "T8170", "T8420")
    args = ["--apks", str(good_app(tmp_path)), "--out", str(tmp_path / "out")]
    assert extract_app.main([*args, "--cache", str(cache), "--facts", str(facts)]) == 0
    assert "screens not known for 1 model: T8420" in capsys.readouterr().out
