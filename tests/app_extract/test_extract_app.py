"""The extractor's command, on a made-up app."""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tests.devices import routing_input

from .fakes import FACTS_FILE, apk, edited, fake_apks, fake_library, numbered

extract_app: Any = importlib.import_module("extract_app")
write: Any = importlib.import_module("app_extract.write")
routing: Any = importlib.import_module("gen_models_routing")

OUTPUTS = {
    "app_routing.json",
    "firebase_rc_EE.json",
    "hb_capability_config.json",
    "device_configuration.json",
    "time_zone_local.json",
}


def good_app(folder: Path, *, move: Mapping[int, str] | None = None) -> Path:
    """An app whose native library has the library's own frame forms, but for ``move``:
    command -> the form it has instead."""
    forms = {name: set(ids) for name, ids in routing_input.FORMS.items()} | {"wrap_1700": {1700}}
    for cmd, form in (move or {}).items():
        for ids in forms.values():
            ids.discard(cmd)
        forms[form].add(cmd)
    files = dict.fromkeys(apk.FILES, b"{}") | {"native": fake_library(numbered(forms))}
    return fake_apks(folder / "apk", files=files)


def test_a_run_writes_inputs_the_generators_accept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    assert extract_app.main(["--apks", str(good_app(tmp_path)), "--out", str(out)]) == 0
    assert {p.name for p in out.iterdir()} == OUTPUTS
    assert routing.drift(routing.load(out / "app_routing.json")) == []
    assert "6.1.40 (build 33274)" in capsys.readouterr().out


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
    assert write.build(app, FACTS_FILE, "6.1.40") == write.build(app, FACTS_FILE, "6.1.40")


def test_an_output_folder_it_cannot_write_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    out.write_text("a file", encoding="utf-8")
    assert extract_app.main(["--apks", str(good_app(tmp_path)), "--out", str(out)]) == 2
    assert "not written" in capsys.readouterr().err
