"""List what differs between regenerated model files and the shipped ones, one per line.

    compare_models.py NEW_DIR [--old DIR]

Exits 1 when anything differs. A new thing description or device handler is marked
"changed at eufy": other differences of that model may come from it.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

MODELS = Path(__file__).resolve().parent.parent / "src/anker_eufy_security/devices/data/models"
_EUFYS = ("source.handler", "source.handler_date", "source.td_version")


def _fields(where: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """``<where><field>: <old> -> <new>`` for each field that differs."""

    def text(entry: Mapping[str, Any], key: str) -> str:
        return json.dumps(entry[key], ensure_ascii=False) if key in entry else "none"

    return [
        f"{where}{key}: {text(old, key)} -> {text(new, key)}"
        + (" (changed at eufy)" if f"{where}{key}".endswith(_EUFYS) else "")
        for key in sorted(old.keys() | new.keys())
        if text(old, key) != text(new, key)
    ]


def compare(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """Every difference between two files of one model."""
    code = old["product_code"]
    parts = ("settings", "source")
    lines = _fields(
        f"{code} ",
        {key: value for key, value in old.items() if key not in parts},
        {key: value for key, value in new.items() if key not in parts},
    )
    lines += _fields(f"{code} source.", old["source"], new["source"])
    before, after = old["settings"], new["settings"]
    for ident in sorted(before.keys() | after.keys()):
        if ident not in after:
            lines.append(f"{code} {ident}: only in the old file")
        elif ident not in before:
            lines.append(f"{code} {ident}: only in the new file")
        else:
            lines += _fields(f"{code} {ident}.", before[ident], after[ident])
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("new", type=Path, help="the folder of the regenerated files")
    parser.add_argument("--old", type=Path, default=MODELS)
    args = parser.parse_args(argv)
    files = [path for path in sorted(args.new.glob("*.json")) if path.name != "INDEX.json"]
    if not files:
        parser.error(f"no model file in {args.new}")
    lines = []
    for path in files:
        old = json.loads((args.old / path.name).read_text(encoding="utf-8"))
        lines += compare(old, json.loads(path.read_text(encoding="utf-8")))
    print(*lines, sep="\n", end="\n" if lines else "")
    print(
        f"{len(lines)} difference{'' if len(lines) == 1 else 's'} in "
        f"{len(files)} model{'' if len(files) == 1 else 's'}"
    )
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
