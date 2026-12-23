"""Extract the settings generator's app inputs from the eufy Android app.

Reads one build's APKs (base and splits, as ``adb pull`` gives them) and writes the routing
input, the lock routes, the product facts, the Remote Config values and three of the app's
own JSON files. What the app does not
show is carried in ``scripts/data/carried_facts.json``. On any error it lists every cause,
exits 2 and writes nothing. docs/how-to/regenerate-models.md, "The routing input".

Runs on a maintainer host (the APKs are not shipped):

    extract_app.py [--apks DIR] [--out DIR] [--facts FILE]
                   [--cache DIR [--product-code CODE ...] [--tool FILE]]

With ``--cache``, the thing descriptions ``thing_models.py fetch`` keeps, it also writes the
settings layout, titles and shown properties of those models and the chime screen's rules. That needs the hermes-decomp
program of ``scripts/data/hermes_decomp.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import gen_app_models

from anker_eufy_security.devices.app_models import APP_MODELS
from app_extract import ExtractError, carried, write

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".work"
APP_VERSION = json.loads(
    (ROOT / "scripts" / "data" / "app_version.json").read_text(encoding="utf-8")
)["app_version"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--apks", type=Path, default=WORK / "apk")
    parser.add_argument("--out", type=Path, default=WORK / "tools" / "data")
    parser.add_argument("--facts", type=Path, default=carried.DEFAULT)
    parser.add_argument("--cache", type=Path, help="thing descriptions, one folder per model")
    parser.add_argument("--product-code", action="append", default=[], help="default: all cached")
    parser.add_argument(
        "--tool", type=Path, default=WORK / "bin" / "hermes-decomp" / "hermes-decomp"
    )
    args = parser.parse_args(argv)
    if args.product_code and args.cache is None:
        parser.error("--product-code needs --cache")
    screens = None
    if args.cache is not None:
        screens = write.Screens(args.cache, args.product_code, args.tool, WORK / "bundle")
    try:
        outputs = write.build(args.apks, args.facts, APP_VERSION, screens)
        write.save(outputs, args.out)
    except ExtractError as err:
        print(err, file=sys.stderr)
        return 2
    except OSError as err:
        print(f"not written: {err}", file=sys.stderr)
        return 2
    routing = json.loads(outputs["app_routing.json"])
    build = routing["source"]["build"]
    print(f"app {APP_VERSION} (build {build}): wrote {', '.join(sorted(outputs))} to {args.out}")
    print(
        f"{len(routing['unproven'])} commands with a frame form but no fact that the app sends them"
    )
    listed = {prefix for prefix, *_ in APP_MODELS}
    configured = gen_app_models.categories(outputs["device_configuration.json"].decode("utf-8"))
    new = sorted(configured.keys() - listed)
    if new:
        plural = "" if len(new) == 1 else "s"
        print(f"{len(new)} product{plural} not in the model list: {', '.join(new)}")
    if "settings_trees.json" in outputs:
        models = carried.load(args.facts, APP_VERSION).models
        unknown = [
            code
            for code in json.loads(outputs["settings_trees.json"])
            if models[code]["ui"] == "unproven"
        ]
        if unknown:
            plural = "" if len(unknown) == 1 else "s"
            print(f"screens not known for {len(unknown)} model{plural}: {', '.join(unknown)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
