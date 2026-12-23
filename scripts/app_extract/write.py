"""Joins what the app says with the facts we carry, checks it and writes the inputs."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import gen_models_routing

from app_extract import ExtractError, apk, carried, frames

_NO_FACTS = carried.Carried({}, {}, {}, {}, {}, {}, {}, {}, {})


def build(apks: Path, facts: Path, version: str) -> dict[str, bytes]:
    """The generators' app inputs, file name -> content, from the APKs in ``apks`` and the
    facts file; ExtractError with every cause found when any part is not as expected."""
    causes: list[str] = []
    app = native = known = None
    try:
        app = apk.read(apks, version)
        native = frames.read(app.files["native"])
    except ExtractError as err:
        causes += err.causes
    try:
        known = carried.load(facts, version)
    except ExtractError as err:
        causes += err.causes
    routing: dict[str, Any] = {}
    if native is not None:
        # The app's own part is checked first, alone: a fact at fault does not hide a move.
        for part in (_NO_FACTS, known):
            if part is None:
                continue
            routing = carried.routing_doc(part, native.forms, native.caller_channel)
            try:
                causes += gen_models_routing.drift(gen_models_routing.parse(routing))
            except gen_models_routing.GeneratorError as err:
                causes.append(str(err))
    if causes or app is None or known is None:
        raise ExtractError(*dict.fromkeys(causes))
    source = {"app_version": app.version, "build": app.build}
    return {
        "app_routing.json": _json(routing | {"source": source}),
        "firebase_rc_EE.json": _json(known.remote_config),
        **{name: content for name, content in app.files.items() if name.endswith(".json")},
    }


def _json(doc: Mapping[str, Any]) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def save(outputs: Mapping[str, bytes], out: Path) -> None:
    """Write every file to ``out``: all under a temporary name first, then renamed. When a
    rename fails, the files already replaced get their old content back."""
    out.mkdir(parents=True, exist_ok=True)
    written = {out / f"{name}.tmp": out / name for name in outputs}
    before = {final: final.read_bytes() for final in written.values() if final.is_file()}
    replaced: list[Path] = []
    try:
        for path, content in zip(written, outputs.values(), strict=True):
            path.write_bytes(content)
        for path, final in written.items():
            path.replace(final)
            replaced.append(final)
    except OSError:
        for final in replaced:
            if final in before:
                final.write_bytes(before[final])
            else:
                final.unlink()
        raise
    finally:
        for path in written:
            path.unlink(missing_ok=True)
