"""The rules of the app's chime screen: its tones, lowest volume and left-out chimes.

The top of the volume range and the repeater flag are carried (``chimes`` in the facts):
two of the app's screens give different tops for the same chime.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any

from app_extract import ExtractError
from app_extract.bundle import Module

TONES = "sec_setting_src_notification_NotificationViewModel.ts"
RANGE = "sec_setting_src_indoorChime_viewModels_ChimeRingtoneSettingViewModel.ts"
SCREEN = "sec_setting_src_indoorChime_MiniBaseChimeSettingScreen.tsx"

_TONE = re.compile(r'\bvalue: "(\d+)", soundName: "([^"\\\n]+)" \}')
_LOWEST = re.compile(r"\bgetChimeVolumeRange = \(\w+\) => \{[^{}]*\{ min: (\d+), max: \w+ \}")
_LEFT_OUT = re.compile(r"\.is(T\w{4})\(\)\) \{\s+let \w+ = (\[[^\]\n]*\]);")


def read(modules: Mapping[str, Module]) -> dict[str, Any]:
    """The rules the bundle shows, as ``gen_chimes.py`` takes them; ExtractError naming each
    module that is missing or of another shape."""
    causes: list[str] = []
    found: dict[str, Any] = {}
    rules: tuple[tuple[str, str, Callable[[str], Any]], ...] = (
        ("tones", TONES, _tones),
        ("volume_min", RANGE, _lowest),
        ("excluded", SCREEN, _left_out),
    )
    for name, module, rule in rules:
        if module not in modules:
            causes.append(f"settings bundle: no module {module}")
            continue
        value = rule(modules[module].body)
        if not value:
            causes.append(f"settings bundle: the chime rule {name} in {module} is not readable")
        found[name] = value
    if causes:
        raise ExtractError(*causes)
    return found


def _tones(body: str) -> list[dict[str, str]] | None:
    """The ring tones in screen order; None unless every place of the app's list is read.
    The decompiler writes the list with its first tone and an empty place for each other
    (``[{…}, , ]`` is three), then fills the places one by one."""
    export = re.search(r"\.ringAlertTonesList = (?!undefined;)(\w+);", body)
    if export is None:
        return None
    name = re.escape(export[1])
    lists = [*re.finditer(rf"\b{name} = \[(\{{[^}}\n]*\}})((?:, )*)\];", body[: export.start()])]
    if not lists:
        return None
    first, places = lists[-1].groups()
    texts = {0: first}
    filled = re.compile(rf"\b{name}\[(\d+)\] = (\{{[^}}\n]*\}});")
    for place, text in filled.findall(body, lists[-1].end(), export.start()):
        texts[int(place)] = text
    tones = [_TONE.search(texts.get(place, "")) for place in range(places.count(",") + 1)]
    if len(texts) != len(tones):
        return None
    return [{"value": t[1], "label": t[2]} for t in tones if t] if all(tones) else None


def _lowest(body: str) -> int | None:
    found = _LOWEST.search(body)
    return int(found[1]) if found else None


def _left_out(body: str) -> dict[str, list[str]] | None:
    """Doorbell prefix -> the chime products its list leaves out."""
    found: dict[str, list[str]] = {}
    for prefix, listed in _LEFT_OUT.findall(body):
        try:
            found[prefix] = json.loads(listed)
        except ValueError:
            return None
        if not found[prefix]:
            return None
    return found or None


def rules_doc(found: Mapping[str, Any], ranges: Mapping[str, Any], version: str) -> dict[str, Any]:
    """The chime input of ``gen_chimes.py``: the rules ``read`` found with the carried
    ``ranges`` per chime product."""
    causes = [
        f"chimes: no fact for {chime}, which {prefix} leaves out"
        for prefix, chimes in found["excluded"].items()
        for chime in chimes
        if chime not in ranges
    ]
    if causes:
        raise ExtractError(*causes)
    return {
        "source": f"the MiniBase Chime screen of app {version}, ranges carried",
        **found,
        "chimes": dict(ranges),
    }
