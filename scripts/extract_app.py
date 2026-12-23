"""Extract the settings generator's app inputs from the eufy Android app.

Reads one build's APKs (base and splits, as ``adb pull`` gives them) and writes the routing
input, the Remote Config values and three of the app's own JSON files. What the app does not
show is carried in ``scripts/data/carried_facts.json``. On any error it lists every cause,
exits 2 and writes nothing. docs/how-to/regenerate-models.md, "The routing input".

Runs on a maintainer host (the APKs are not shipped):

    extract_app.py [--apks DIR] [--out DIR] [--facts FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app_extract import ExtractError, carried, write

ROOT = Path(__file__).resolve().parent.parent
APP_VERSION = json.loads(
    (ROOT / "scripts" / "data" / "app_version.json").read_text(encoding="utf-8")
)["app_version"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--apks", type=Path, default=ROOT / ".work" / "apk")
    parser.add_argument("--out", type=Path, default=ROOT / ".work" / "tools" / "data")
    parser.add_argument("--facts", type=Path, default=carried.DEFAULT)
    args = parser.parse_args(argv)
    try:
        outputs = write.build(args.apks, args.facts, APP_VERSION)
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
