"""Generate ``src/anker_eufy_security/devices/app_models.py``: every product the eufy app names.

Two inputs, both written by ``scripts/extract_app.py``:
the app's device configuration (``device_configuration.json``: per product code its parent in
a category tree, ``T8162`` → ``BatteryCamera`` → ``Camera`` → ``Base``), and the product
facts (``app_products.json``: per serial prefix the app's constant naming it, e.g.
``CAMERA2C`` for ``T8113``, its cloud ``device_type``, whether the app addresses it as a
station and whether its live player adds no view mode to a live open). The app's own code
for those facts is packed, so they are carried in ``scripts/data/carried_facts.json``.

The output lists, per five-character prefix either names: the constant, its device kind,
the cloud ``device_type``, and its product categories, nearest first. The kind is the
app's product category (:data:`CATEGORY_KINDS`), as the app decides whether a product
shows a camera card and opens a live view. A product the configuration files under no
category takes the kind its constant's name reads as (:data:`KIND_RULES`). ``--check``
compares with the committed module.

Runs on a maintainer host (the inputs are not shipped):

    gen_app_models.py [--products FILE] [--device-config FILE] [--out FILE]
                      [--check] [--allow-shrink]

It writes nothing when an input is missing or not readable (exit 2), when the inputs give
no rows, no station prefix or no view-mode prefix, or fewer than :data:`SHRINK_MARGIN` of
the rows ``--out`` holds unless ``--allow-shrink`` (exit 1).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "src" / "anker_eufy_security" / "devices" / "app_models.py"
DATA = ROOT / ".work" / "tools" / "data"
DEFAULT_PRODUCTS = DATA / "app_products.json"
DEFAULT_CONFIG = DATA / "device_configuration.json"
#: The share of ``--out``'s rows a run must keep without ``--allow-shrink``.
SHRINK_MARGIN = 0.9
PREFIX = re.compile(r"T[0-9A-Z]{4}")
#: A product code key of the device configuration (``T8110E``, ``T87B0-V``); every
#: other key is a category label.
PRODUCT_CODE = re.compile(r"T[0-9][0-9A-Z-]*")
#: The configuration's root, which every product and category descends from.
ROOT_CATEGORY = "Base"

_ROW = re.compile(r'^    \("', re.MULTILINE)

#: Kind by the words of the app's constant name, first match wins. A siren accessory
#: (``SIREN_SENSOR``) is no sensor and a chime (``DOORBELL_CHIME_8028``) no doorbell:
#: they sound, they do not trigger or ring.
KIND_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("other", ("SIREN", "CHIME")),
    ("station", ("STATION",)),
    ("keypad", ("KEYPAD",)),
    ("lock", ("LOCK",)),
    ("doorbell", ("DOORBELL",)),
    ("sensor", ("SENSOR",)),
    ("camera", ("CAM", "CAMERA", "DOGCAM", "FLOODLIGHT", "FLOODLIGHT2", "WALLLIGHT")),
)
OTHER = "other"

#: Kind by the app's product category; the nearest category of a product that is listed
#: here decides, any other category reads as ``other``. A video doorbell and a video lock
#: are cameras to the app too, a siren a sensor (see :data:`KIND_RULES`).
CATEGORY_KINDS: dict[str, str] = {
    "HomeBase": "station",
    "VideoDoorbell": "doorbell",
    "VideoSmartLock": "lock",
    "SmartLock": "lock",
    "SirenSensor": "other",
    "Sensor": "sensor",
    "Camera": "camera",
}

Row = tuple[str, str | None, str, int | None, tuple[str, ...]]


def kind_of(constant: str) -> str:
    """The device kind a constant's name reads as (:data:`KIND_RULES`), else ``other``."""
    words = set(constant.split("_"))
    words |= {w.rstrip("0123456789") for w in words}  # CAMERA2C → CAMERA, CAMERA3 → CAMERA
    words |= {re.sub(r"\d.*$", "", w) for w in words}
    for kind, markers in KIND_RULES:
        if words & set(markers):
            return kind
    return OTHER


def category_kind(categories: tuple[str, ...]) -> str | None:
    """The kind of a product with ``categories`` (nearest first, :data:`CATEGORY_KINDS`);
    None for a product under no category."""
    for category in categories:
        if category in CATEGORY_KINDS:
            return CATEGORY_KINDS[category]
    return OTHER if categories else None


def categories(text: str) -> dict[str, tuple[str, ...]]:
    """Each five-character product code of the device configuration with its categories,
    nearest first, the root left out. A product filed under another product (a variant
    code) inherits that product's categories. A parent cycle raises ``ValueError``."""
    entries = json.loads(text)
    label = {key.upper(): key for key in entries}
    parent = {key.upper(): (value.get("parent") or "").upper() for key, value in entries.items()}
    out: dict[str, tuple[str, ...]] = {}
    for key in label:
        if not PRODUCT_CODE.fullmatch(key) or not PREFIX.fullmatch(key):
            continue
        chain: list[str] = []
        seen = {key}
        node = parent[key]
        while node and node in label:
            if node in seen:
                raise ValueError(f"{key}: parent cycle at {label[node]}")
            seen.add(node)
            if not PRODUCT_CODE.fullmatch(node) and label[node] != ROOT_CATEGORY:
                chain.append(label[node])
            node = parent[node]
        out[key] = tuple(chain)
    return out


def build(
    constants: Mapping[str, str | None],
    types: Mapping[str, int],
    categorised: Mapping[str, tuple[str, ...]],
) -> list[Row]:
    """The rows ``(prefix, constant, kind, device_type, categories)`` sorted by prefix.
    Under the generic ``Sensor`` category, which also holds the keypad, a constant reading
    as a keypad keeps it one."""
    rows: list[Row] = []
    for prefix in sorted({*constants, *types, *categorised}):
        constant = constants.get(prefix)
        cats = categorised.get(prefix, ())
        name_kind = kind_of(constant or "")
        kind = category_kind(cats) or name_kind
        if kind == "sensor" and name_kind == "keypad":
            kind = name_kind
        rows.append((prefix, constant, kind, types.get(prefix), cats))
    return rows


def _literal(row: Row) -> str:
    prefix, constant, kind, device_type, cats = row
    name = "None" if constant is None else f'"{constant}"'
    chain = "(" + ", ".join(f'"{c}"' for c in cats) + ("," if len(cats) == 1 else "") + ")"
    return f'    ("{prefix}", {name}, "{kind}", {device_type}, {chain}),'


def render(
    rows: list[Row],
    app_version: str,
    stations: frozenset[str],
    no_view_mode: frozenset[str],
) -> str:
    """The generated module's text."""
    lines = [
        f'"""Product models of the eufy Security app {app_version}: generated by',
        "``scripts/gen_app_models.py``, do not edit.",
        "",
        "Per serial prefix: the app's constant naming it (None where none does), its device",
        "kind, the cloud ``device_type`` from the app's device-type map (None where it gives",
        "none) and the app's product categories, nearest first (empty where the app files",
        "it under none). :data:`APP_STATIONS`: the serial prefixes the app addresses as a",
        "station. :data:`APP_NO_VIEW_MODE`: the serial prefixes whose live player adds no",
        'view mode to a live open."""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import Final",
        "",
        f'APP_VERSION: Final = "{app_version}"',
        "",
        "# fmt: off",
        "APP_MODELS: Final[tuple[tuple[str, str | None, str, int | None, tuple[str, ...]], ...]] = (",
    ]
    lines += [_literal(row) for row in rows]
    lines += [")", "#: A command to a station of these prefixes itself names channel 255."]
    lines += ["APP_STATIONS: Final[frozenset[str]] = frozenset({"]
    lines += [f'    "{prefix}",' for prefix in sorted(stations)]
    lines += ["})", "#: A live open on a device of these prefixes carries no view mode outside a"]
    lines += ["#: multi-live view (devices/live_view.py ``player_view``)."]
    lines += ["APP_NO_VIEW_MODE: Final[frozenset[str]] = frozenset({"]
    lines += [f'    "{prefix}",' for prefix in sorted(no_view_mode)]
    lines += ["})", "# fmt: on", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--products", type=Path, default=DEFAULT_PRODUCTS, help="the product facts JSON"
    )
    parser.add_argument(
        "--device-config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="the app's device configuration JSON",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="compare with --out, write nothing")
    parser.add_argument(
        "--allow-shrink", action="store_true", help="write even when rows drop beyond the margin"
    )
    args = parser.parse_args(argv)
    unreadable = (OSError, ValueError, KeyError, TypeError, AttributeError)
    try:
        doc = json.loads(args.products.read_text(encoding="utf-8"))
        version, products = doc["source"]["app_version"], doc["products"]
        constants = {prefix: product["constant"] for prefix, product in products.items()}
        types = {p: v["device_type"] for p, v in products.items() if v["device_type"] is not None}
        stations = frozenset(p for p, v in products.items() if v["station"])
        no_view_mode = frozenset(p for p, v in products.items() if v["no_view_mode"])
    except unreadable as err:
        print(f"{args.products}: not readable ({err!r})", file=sys.stderr)
        return 2
    try:
        categorised = categories(args.device_config.read_text(encoding="utf-8"))
    except unreadable as err:
        print(f"{args.device_config}: not readable ({err!r})", file=sys.stderr)
        return 2
    rows = build(constants, types, categorised)
    if not rows:
        print("no models in the inputs; nothing written", file=sys.stderr)
        return 1
    if not stations:
        print("no station prefix in --products; nothing written", file=sys.stderr)
        return 1
    if not no_view_mode:
        print("no view-mode prefix in --products; nothing written", file=sys.stderr)
        return 1
    before = len(_ROW.findall(args.out.read_text(encoding="utf-8"))) if args.out.is_file() else 0
    if len(rows) < before * SHRINK_MARGIN and not args.allow_shrink:
        print(
            f"{len(rows)} models against {before} in {args.out}; nothing written "
            "(--allow-shrink to write)",
            file=sys.stderr,
        )
        return 1
    text = render(rows, version, stations, no_view_mode)
    if args.check:
        same = args.out.is_file() and args.out.read_text(encoding="utf-8") == text
        print("check: up to date" if same else f"check: {args.out} differs")
        return 0 if same else 1
    args.out.write_text(text, encoding="utf-8")
    print(f"{len(rows)} models written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
