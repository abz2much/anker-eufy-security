"""Record a fingerprint of every write the bundled models make.

    model_writes.py [--models DIR]

Writes ``scripts/data/model_writes.json``: ``{product_code: {setting: fingerprint}}`` for
each setting writable in some context, from what shapes its write (the recipe or recipe
table, accepted values, bit, flags, domain, and for a mask write the parameter it reads
first) and the choice titles it shows. Run it after regenerating; a recorded write that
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
FIELDS = (
    *("access", "kind", "write", "write_table", "values", "min", "max", "step"),
    *("bit", "flags", "domain", "labels"),
)


def _fields(entry: dict[str, Any], masked: bool) -> dict[str, Any]:
    """The write-shaping fields ``entry`` sets; for a bit or flags write, also the parameter
    its current mask is read from, since the write sends that whole mask."""
    out = {field: entry[field] for field in FIELDS if field in entry}
    if (masked or "bit" in entry or entry.get("kind") == "flags") and "read" in entry:
        out["read.param"] = (entry["read"] or {}).get("param")
    return out


def _print(entry: dict[str, Any]) -> str:
    """A short fingerprint of the fields that shape a setting's write or the choices it
    shows, in every context."""
    masked = "bit" in entry or entry.get("kind") == "flags"
    shape = [
        _fields(entry, masked),
        [
            [sorted(item["names"]), _fields(item["entry"], masked)]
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
