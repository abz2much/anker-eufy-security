"""No bundled model's existing write changes or disappears unnoticed.

``scripts/data/model_writes.json`` holds a fingerprint of every write the bundled models
make (``scripts/model_writes.py``). A model whose recorded write changes or disappears is
held back, its file kept as released, until the new write is checked on a real device of
that model; only then is the fingerprint updated. A reworded or added label needs no device
check, a moved one does (docs/how-to/regenerate-models.md).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "src" / "anker_eufy_security" / "devices" / "data" / "models"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("model_writes", ROOT / "scripts/model_writes.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


model_writes = _load()
RECORDED: dict[str, dict[str, str]] = json.loads(model_writes.RECORD.read_text(encoding="utf-8"))


def test_no_recorded_write_changes_or_disappears() -> None:
    current = model_writes.write_prints(MODELS)
    changed = {
        code: sorted(
            key for key, value in writes.items() if current.get(code, {}).get(key) != value
        )
        for code, writes in RECORDED.items()
    }
    assert not {code: keys for code, keys in changed.items() if keys}, (
        "an existing write changes or disappears: keep these models' files as released "
        "until the new write is checked on a real device"
    )


def test_every_write_is_recorded() -> None:
    current = model_writes.write_prints(MODELS)
    missing = {
        code: sorted(writes.keys() - RECORDED.get(code, {}).keys())
        for code, writes in current.items()
    }
    assert not {code: keys for code, keys in missing.items() if keys}, (
        "new writes are not recorded: run scripts/model_writes.py"
    )


_BASE: dict[str, Any] = {
    "access": "rw",
    "kind": "enum",
    "values": [0, 1],
    "labels": {"0": "Off", "1": "On"},
    "read": {"map": None, "param": 6027},
    "bit": 4,
    "flags": {"a": 1},
    "write_table": {"0": {"cmd": 1013}, "1": {"cmd": 1014}},
}


def _prints(tmp_path: Path, entry: dict[str, Any]) -> dict[str, str]:
    (tmp_path / "T0001.json").write_text(
        json.dumps({"product_code": "T0001", "settings": {"key": entry}}), encoding="utf-8"
    )
    prints: dict[str, dict[str, str]] = model_writes.write_prints(tmp_path)
    return prints["T0001"]


@pytest.mark.parametrize(
    "change",
    [
        {"write_table": {"0": {"cmd": 99999}, "1": {"cmd": 1014}}},
        {"flags": {"a": 2}},
        {"read": {"map": None, "param": 6028}},
        {"labels": {"0": "On", "1": "Off"}},
        {"labels": {"0": "Off", "1": "Enabled"}},
    ],
    ids=["write_table", "flags", "bit read param", "labels swapped", "label reworded"],
)
def test_a_change_to_what_a_write_sends_or_shows_changes_its_print(
    tmp_path: Path, change: dict[str, Any]
) -> None:
    before = _prints(tmp_path, _BASE)
    assert _prints(tmp_path, {**_BASE, **change}) != before


def test_a_read_change_on_a_plain_write_keeps_its_print(tmp_path: Path) -> None:
    plain = {k: v for k, v in _BASE.items() if k not in ("bit", "flags")}
    changed = {**plain, "read": {"map": {"1": 1}, "param": 6028, "view": 2}}
    assert _prints(tmp_path, changed) == _prints(tmp_path, plain)
