"""Joins what the app says with the facts we carry, checks it and writes the inputs."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import gen_app_models
import gen_models_routing

from app_extract import ExtractError, apk, bundle, carried, chimes, frames, layout

_NO_FACTS = carried.Carried({}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {})


@dataclass(frozen=True)
class Screens:
    """What the layout and title inputs need beside the APKs: the thing-description
    ``cache`` and the models of it to read (none: all), the decompiler and its folder."""

    cache: Path
    codes: Sequence[str]
    tool: Path
    work: Path


def build(
    apks: Path, facts: Path, version: str, screens: Screens | None = None
) -> dict[str, bytes]:
    """The generators' app inputs, file name -> content, from the APKs in ``apks`` and the
    facts file, with the layout and titles when ``screens`` is given; ExtractError with
    every cause found when any part is not as expected."""
    causes: list[str] = []
    app = native = known = None
    layouts: dict[str, bytes] = {}
    try:
        app = apk.read(apks, version)
        native = frames.read(app.files["native"])
    except ExtractError as err:
        causes += err.causes
    if app is not None:
        try:
            config = app.files["device_configuration.json"].decode("utf-8")
            if not any(gen_app_models.categories(config).values()):
                causes.append("device_configuration.json: no product has a category")
        except (ValueError, TypeError, AttributeError) as err:
            causes.append(f"device_configuration.json: another shape ({err})")
    try:
        known = carried.load(facts, version)
    except ExtractError as err:
        causes += err.causes
    if screens is not None:
        try:
            layouts = _layouts(apks, screens, known, version)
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
        "app_products.json": _json({"source": source, "products": known.products}),
        "lock_routes.json": _json({"models": known.locks}),
        **{name: content for name, content in app.files.items() if name.endswith(".json")},
        **layouts,
    }


def _layouts(
    apks: Path, screens: Screens, known: carried.Carried | None, version: str
) -> dict[str, bytes]:
    """The layout and title inputs of the models in ``screens``, and the chime rules."""
    causes: list[str] = []
    found: dict[str, frozenset[str]] = {}
    placed: dict[str, frozenset[str]] = {}
    titles: dict[str, Any] = {}
    ringing: dict[str, Any] = {}
    try:
        modules = bundle.read(apks, screens.tool, screens.work)
        found = layout.pages(modules)
        titles = carried.titles_doc(known or _NO_FACTS, bundle.english(modules))
        placed = layout.placed(found, (known or _NO_FACTS).pages)
        ringing = chimes.read(modules)
        if known is not None:
            ringing = chimes.rules_doc(ringing, known.chimes, version)
    except ExtractError as err:
        causes += err.causes
    codes = screens.codes or sorted(p.parent.name for p in screens.cache.glob("*/td.json"))
    if not codes:
        causes.append(f"{screens.cache}: no thing description")
    trees = {}
    for code in codes:
        try:
            td = json.loads((screens.cache / code / "td.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            causes.append(f"{code}: no thing description ({err})")
            continue
        if known is None:
            continue
        model = known.models.get(code)
        if model is None:
            causes.append(f"{code}: no fact says which settings screens it has")
            continue
        try:
            trees[code] = layout.tree(placed, td, ui=model["ui"], gates=model["gates"])
        except ExtractError as err:
            causes += err.causes
        except (AttributeError, KeyError, TypeError) as err:
            causes.append(f"{code}: a thing description of another shape ({err})")
    if causes or known is None:
        raise ExtractError(*causes)
    on_pages = {ident: [page] for ident, page in known.pages.items() if page is not None}
    return {
        "app_chime_rules.json": _json(ringing),
        "app_choice_labels.json": _json(carried.labels_doc(known, trees)),
        "settings_trees.json": _json(trees),
        "app_setting_titles.json": _json(titles),
        "app_shown.json": _json(layout.shown(found, known.cards, known.shown | on_pages)),
    }


def _json(doc: Mapping[str, Any]) -> bytes:
    return (json.dumps(doc, indent=1) + "\n").encode()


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
