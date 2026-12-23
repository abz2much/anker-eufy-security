"""Where the app shows each setting: its pages, their settings and the positions on them."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from gen_models_codec import specs_of

from app_extract import ExtractError, bundle

_OWN = "sec_setting_src_"  # eufy's own source files, beside the packages it uses
_ROUTE = re.compile(r"NavigationKeys\.(\w+), component: ([^}\n]+?) \}")
_REQUIRED = re.compile(r"require\(dependencyMap\[(\d+)\]\)")


def _settings(modules: Mapping[str, bundle.Module]) -> dict[str, frozenset[str]]:
    """Source file of the app -> the identifiers of the settings it names."""
    table = bundle.identifiers(modules)
    return {
        name: frozenset(
            table[key] for key in re.findall(r"\bDMKeys\.(\w+)", module.body) if key in table
        )
        for name, module in modules.items()
        if name.startswith(_OWN)
    }


def routes(modules: Mapping[str, bundle.Module]) -> dict[str, str]:
    """Page name (as the app's code names it) -> the source file of its screen."""
    config = modules[bundle.ROUTES]
    found: dict[str, str] = {}
    causes = []
    for page, component in _ROUTE.findall(config.body):
        required = _REQUIRED.match(component)
        if required is None:  # a variable the required module was put in
            variable = re.escape(component.partition(".")[0])
            required = re.search(rf"\b{variable} = (?:\w+\()?{_REQUIRED.pattern}", config.body)
        index = int(required[1]) if required else len(config.deps)
        screen = config.deps[index] if index < len(config.deps) else None
        if screen is None:
            causes.append(f"settings bundle: page {page}: its screen is not found")
        else:
            found.setdefault(page, screen)
    if not found and not causes:
        causes.append(f"settings bundle: no page in {bundle.ROUTES}")
    if causes:
        raise ExtractError(*causes)
    return found


def pages(modules: Mapping[str, bundle.Module]) -> dict[str, frozenset[str]]:
    """Page name -> the identifiers of its settings: those its screen names, and those of
    the view models of the same feature (source folder) that the screen requires itself.
    ExtractError when a screen is missing or no screen names a setting."""
    settings = _settings(modules)
    found = {}
    screens = routes(modules)
    missing = [
        f"settings bundle: page {page}: no module {screen}"
        for page, screen in screens.items()
        if screen not in modules
    ]
    if missing:
        raise ExtractError(*missing)
    for page, screen in screens.items():
        required = modules[screen].deps
        files = [screen, *(name for name in required if name and _is_model_of(name, screen))]
        found[page] = frozenset().union(*(settings.get(name, ()) for name in files))
    if not any(found.values()):
        raise ExtractError("settings bundle: no page names a setting")
    return found


def placed(
    found: Mapping[str, frozenset[str]], pages: Mapping[str, str | None]
) -> dict[str, frozenset[str]]:
    """The pages in ``found``, each setting of ``pages`` only on the page it names (None: on
    none)."""
    causes = [
        f"carried page of {ident}: the app has no page {page}"
        for ident, page in pages.items()
        if page is not None and page not in found
    ]
    if causes:
        raise ExtractError(*causes)
    return {
        page: (idents - pages.keys()) | {ident for ident, at in pages.items() if at == page}
        for page, idents in found.items()
    }


def _is_model_of(name: str, screen: str) -> bool:
    """Whether ``name`` is a view model (the app also spells it "modal") of the feature,
    the source folder, that ``screen`` belongs to."""

    def folder(file: str) -> str:
        return file.removeprefix(_OWN).partition("_")[0]

    return re.search("ViewMod[ae]l", name) is not None and folder(name) == folder(screen)


def positions(td: Mapping[str, Any]) -> dict[str, dict[str, list[str]]]:
    """The positions a model's thing description gives its settings: layout property ->
    page -> ``<identifier>#<group>#<order>``."""
    out = {}
    for prop in td.get("properties", []):
        ident = str(prop.get("identifier"))
        text = specs_of(prop).get("defaultValue")
        if not ident.endswith("_model_config") or not text:
            continue
        try:
            config = json.loads(text)
            placed = config.get("position", {})
            whole = all(isinstance(keys, list) for keys in placed.values())
        except (ValueError, TypeError, AttributeError) as err:
            raise ExtractError(f"{td.get('product_code')}: {ident}: not readable ({err})") from err
        if not whole:
            raise ExtractError(f"{td.get('product_code')}: {ident}: a page without a list")
        if placed:
            out[ident] = placed
    return out


def tree(
    found: Mapping[str, frozenset[str]], td: Mapping[str, Any], *, ui: str, gates: list[Any]
) -> dict[str, Any]:
    """One model's settings tree, as ``gen_models_join`` reads it. ``ui`` is ``rn``,
    ``native`` or ``unproven``, which the generator takes as native; ``gates`` are the settings the app shows for one value of another, which the
    generator wants as the text the thing description gives that value."""
    gated = {ident for gate in gates for ident in gate["when"]}
    properties = {
        prop["identifier"]: {
            "enum": [
                [row.get("value"), None, row.get("desc")]
                for row in specs_of(prop).get("eunmList") or []
            ]
        }
        for prop in td.get("properties", [])
        if prop.get("identifier") in gated
    }

    def text(ident: str, value: str) -> Any:
        rows = properties.get(ident, {"enum": []})["enum"]
        found = [desc for listed, _, desc in rows if str(listed) == value]
        if len(found) != 1:
            raise ExtractError(f"{td.get('product_code')}: gate on {ident}: no one value {value}")
        return found[0]

    return {
        "settings_ui": "rn" if ui == "rn" else "native",
        "pages": {
            "app": [{"route": page, "props": sorted(ids)} for page, ids in sorted(found.items())]
        },
        "positions": positions(td),
        "gates": [
            gate | {"when": {ident: text(ident, value) for ident, value in gate["when"].items()}}
            for gate in gates
        ],
        "properties": properties,
    }


def shown(
    found: Mapping[str, frozenset[str]],
    cards: Mapping[str, list[str]],
    others: Mapping[str, list[str]],
) -> dict[str, Any]:
    """The settings the app shows: on its ``pages`` (``others``: carried, for the ones whose
    page we can't read; empty for one no page shows), and on its device ``cards``, most of whose code we can't read
    (carried)."""
    where = {ident: list(places) for ident, places in others.items()}
    for page, idents in sorted(found.items()):
        for ident in sorted(idents):
            if others.get(ident) != []:
                where.setdefault(ident, []).append(page)
    return {"pages": {i: places for i, places in where.items() if places}, "cards": dict(cards)}
