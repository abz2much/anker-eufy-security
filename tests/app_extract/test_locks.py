"""The carried lock table, in the shape its generator reads."""

from __future__ import annotations

import importlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from .fakes import APP_VERSION, FACTS_FILE, edited

carried: Any = importlib.import_module("app_extract.carried")
gen_lock_routes: Any = importlib.import_module("gen_lock_routes")
ExtractError: Any = importlib.import_module("app_extract").ExtractError


def test_the_carried_locks_give_the_shipped_table(tmp_path: Path) -> None:
    facts = carried.load(FACTS_FILE, APP_VERSION)
    routes, remote = tmp_path / "lock_routes.json", tmp_path / "remote.json"
    routes.write_text(json.dumps({"models": facts.locks}), encoding="utf-8")
    remote.write_text(json.dumps(facts.remote_config), encoding="utf-8")
    text = gen_lock_routes.render(gen_lock_routes.generate(routes, remote))
    assert text == gen_lock_routes.DEFAULT_OUT.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("key", "change"),
    [
        ("T8500", {"p2p": "Unheard"}),
        ("T8500", {"p2p": ["Station"]}),
        ("T8500", {"mqtt": "sometimes"}),
        ("T8500", {"prefix": "T8501"}),
        ("T8500", {"ecdh_param": "6610"}),
        ("T8500", {"plain_1961": "no"}),
        ("T8502", {"hkdf": {"main": "2.2.0.0"}}),
        ("T8502", {"hkdf": {"main_key": ["a"], "main": "1", "wifi_key": "b", "wifi": "1"}}),
        ("T8502", {"hkdf": {"main_key": "a", "main": None, "wifi_key": "b", "wifi": "1"}}),
        ("T8506_8", {"serial_char": ["6", "8"]}),
        ("T8506_8", {"serial_char": [6, "9"]}),
        ("T8506_8", {"serial_char": None}),
    ],
)
def test_a_lock_the_generator_cannot_take_is_refused(
    tmp_path: Path, key: str, change: Mapping[str, Any]
) -> None:
    facts = edited(tmp_path, ("locks", key, lambda e: e["value"].update(change)))
    with pytest.raises(ExtractError, match=f"locks {key}"):
        carried.load(facts, APP_VERSION)


def test_a_lock_fact_without_a_member_is_refused(tmp_path: Path) -> None:
    facts = edited(tmp_path, ("locks", "T8500", lambda e: e["value"].pop("mqtt")))
    with pytest.raises(ExtractError, match="locks T8500"):
        carried.load(facts, APP_VERSION)


def test_a_serial_row_without_the_plain_one_is_refused(tmp_path: Path) -> None:
    doc = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    del doc["locks"]["T8506"]
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExtractError, match="T8506"):
        carried.load(path, APP_VERSION)
