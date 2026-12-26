"""Record a fingerprint of every write the bundled models make.

    model_writes.py [--models DIR]

Writes ``scripts/data/model_writes.json``: ``{product_code: {setting: fingerprint}}`` for
each setting writable in some context. Run it after regenerating; a recorded write that
changes or disappears fails ``tests/devices/test_model_writes.py`` until it is checked on a
real device and recorded again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "src/anker_eufy_security/devices/data/models"
RECORD = ROOT / "scripts/data/model_writes.json"
FIELDS = ("access", "kind", "write", "values", "min", "max", "step", "bit", "domain")


def _print(entry: dict[str, Any]) -> str:
    """A short fingerprint of the fields that shape a setting's write, in every context."""
    shape = [
        {field: entry.get(field) for field in FIELDS},
        [
            [sorted(item["names"]), {f: item["entry"][f] for f in FIELDS if f in item["entry"]}]
            for item in entry.get("contexts", [])
        ],
    ]
    return hashlib.sha256(json.dumps(shape, sort_keys=True).encode()).hexdigest()[:16]


def write_prints(models: Path) -> dict[str, dict[str, str]]:
    """``{product_code: {setting: fingerprint}}`` for the model files in ``models``."""
    out: dict[str, dict[str, str]] = {}
    for path in sorted(models.glob("*.json")):
        if path.name == "INDEX.json":
            continue
        model = json.loads(path.read_text(encoding="utf-8"))
        out[model["product_code"]] = {
            key: _print(entry)
            for key, entry in sorted(model["settings"].items())
            if entry["access"] == "rw"
            or any(item["entry"].get("access") == "rw" for item in entry.get("contexts", []))
        }
    return out


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--models", type=Path, default=MODELS)
    args = parser.parse_args(argv)
    RECORD.write_text(json.dumps(write_prints(args.models), indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
