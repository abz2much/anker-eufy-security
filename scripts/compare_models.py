"""List what differs between regenerated model files and the shipped ones, one per line.

    compare_models.py NEW_DIR [--old DIR] [--summary]

Exits 1 when anything differs, 2 when a file is no model file. A new thing description or
device handler is marked "changed at eufy": other differences of that model may come from it.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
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


def changed_at_eufy(old: Mapping[str, Any], new: Mapping[str, Any]) -> bool:
    """Whether the new file was made from another thing description or handler."""
    return any(old["source"].get(k) != new["source"].get(k) for k in ("handler", "td_version"))


def _read(path: Path) -> dict[str, Any]:
    """The model file at ``path``; ValueError naming it when it is none."""
    try:
        model = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise ValueError(f"{path}: not readable ({err})") from err
    if not isinstance(model, dict) or not all(
        isinstance(model.get(part), dict) for part in ("settings", "source")
    ):
        raise ValueError(f"{path}: not a model file")
    return model


def _summary(title: str, models: Sequence[Sequence[str]]) -> str:
    """How many models of a group match, and how often each field differs."""
    fields: Counter[str] = Counter()
    for lines in models:
        for line in lines:
            name = line.split(": ", 1)[0].split(" ", 1)[1]
            fields[name.rpartition(".")[2] if "." in name else "setting"] += 1
    same = sum(not lines for lines in models)
    counts = ", ".join(f"{name} {count}" for name, count in fields.most_common())
    return (
        f"{title}: {same} of {len(models)} "
        f"{'model matches' if len(models) == 1 else 'models match'}"
        + (f"; {counts}" * bool(counts))
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("new", type=Path, help="the folder of the regenerated files")
    parser.add_argument("--old", type=Path, default=MODELS)
    parser.add_argument("--summary", action="store_true", help="counts instead of each line")
    args = parser.parse_args(argv)
    files = [path for path in sorted(args.new.glob("*.json")) if path.name != "INDEX.json"]
    if not files:
        parser.error(f"no model file in {args.new}")
    groups: dict[str, list[list[str]]] = {"unchanged": [], "changed at eufy": []}
    new_models, lines = 0, []
    for path in files:
        try:
            new = _read(path)
            old = _read(args.old / path.name) if (args.old / path.name).exists() else None
        except ValueError as err:
            parser.error(str(err))
        if old is None:
            new_models += 1
            lines.append(f"{path.stem}: new model")
            continue
        found = compare(old, new)
        lines += found
        changed = changed_at_eufy(old, new)
        groups["changed at eufy" if changed else "unchanged"].append(
            [line for line in found if " source." not in line] if changed else found
        )
    if args.summary:
        print(*(_summary(title, models) for title, models in groups.items()), sep="\n")
        print(f"new: {new_models}")
    else:
        print(*lines, sep="\n", end="\n" if lines else "")
        print(
            f"{len(lines)} difference{'' if len(lines) == 1 else 's'} in "
            f"{len(files)} model{'' if len(files) == 1 else 's'}"
        )
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
