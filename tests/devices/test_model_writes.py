"""No bundled model's existing write changes or disappears unnoticed.

``scripts/data/model_writes.json`` holds a fingerprint of every write the bundled models
make (``scripts/model_writes.py``). A model whose recorded write changes or disappears is
held back, its file kept as released, until the new write is checked on a real device of
that model; only then is the fingerprint updated (docs/how-to/regenerate-models.md).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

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
