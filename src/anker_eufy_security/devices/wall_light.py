"""The Wall Light Cam S100 (T84A1)'s lighting: what each of its three contexts shows.

The light has three lighting contexts, manual (turned on by hand), schedule and motion,
each in one of three modes: daily white (cold, warm or very warm), a colour from the
light's own palette, or a dynamic theme from its theme list. The eufy app's thing
description for the T84A1 carries only the manual daily white (6361); the rest is
bropat's eufy-security-client (MIT), whose wall light support one S100 owner reported
working for daily white and themes (through fuatakgun's eufy_security, October 2023,
firmware 1.0.8.8). **Unverified here.**

Choosing a value is also choosing the mode: there is no mode command. The mode
parameters (6381-6383) are only read. A theme is picked by its place in the theme list.
The colour, the palette and the themes are read only: no colour write has been shown to
work on a real light (bropat/eufy-security-ws#293 shows it refused).
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from types import MappingProxyType
from typing import Any, Final

from ..p2p._json import parse_json
from .recipes import Recipe, RecipeCommand

WALL_LIGHT_MODELS: Final = frozenset({"T84A1"})


class LightingContext(StrEnum):
    """When the light shows a lighting choice."""

    MANUAL = "manual"
    SCHEDULE = "schedule"
    MOTION = "motion"


class LightingMode(IntEnum):
    """A context's mode, as its mode parameter reports it."""

    DAILY = 0
    COLOURED = 1
    DYNAMIC = 2


class DailyLighting(IntEnum):
    """Daily white."""

    COLD = 0
    WARM = 1
    VERY_WARM = 2


class ThemeEffect(IntEnum):
    """How a dynamic theme moves between its colours."""

    FADE = 1
    BLINK = 2


@dataclass(frozen=True, slots=True)
class _ContextParams:
    mode: int
    daily: int
    colour: int
    dynamic: int


_PARAMS: Final[Mapping[LightingContext, _ContextParams]] = MappingProxyType(
    {
        LightingContext.MANUAL: _ContextParams(6381, 6361, 6384, 6366),
        LightingContext.SCHEDULE: _ContextParams(6382, 6367, 6385, 6372),
        LightingContext.MOTION: _ContextParams(6383, 6373, 6386, 6378),
    }
)
PALETTE_PARAM: Final = 6379
THEMES_PARAM: Final = 6380
#: The eufy app's own setting for the manual daily white (its write, not bropat's).
MANUAL_DAILY_SETTING: Final = "light_daily_lighting"


@dataclass(frozen=True, slots=True)
class RGBColour:
    """A colour, 0-255 per channel."""

    red: int
    green: int
    blue: int

    @classmethod
    def from_decimal(cls, value: int) -> RGBColour:
        """The device's form: ``0xRRGGBB`` as an integer."""
        return cls((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)

    @property
    def hex(self) -> str:
        return f"#{self.red:02x}{self.green:02x}{self.blue:02x}"


@dataclass(frozen=True, slots=True)
class DynamicTheme:
    """One theme of the light's list."""

    name: str
    effect: ThemeEffect | None
    speed_ms: int
    colours: tuple[RGBColour, ...]


@dataclass(frozen=True, slots=True)
class ContextLighting:
    """One context's lighting as last reported; None where unreported or unreadable."""

    mode: LightingMode | None
    daily: DailyLighting | None
    colour: RGBColour | None
    theme: int | None
    """The place in :attr:`WallLighting.themes` of the context's theme."""


@dataclass(frozen=True, slots=True)
class WallLighting:
    """The light's palette, themes and each context's lighting."""

    palette: tuple[RGBColour, ...]
    themes: tuple[DynamicTheme, ...]
    contexts: Mapping[LightingContext, ContextLighting]


def has_wall_lighting(product_code: str | None) -> bool:
    """Whether ``product_code`` is a model with this lighting."""
    return product_code in WALL_LIGHT_MODELS


def _json(raw: str | None) -> Any:
    """``raw`` as JSON text or base64 JSON; None when neither."""
    if not raw:
        return None
    text = raw.strip()
    try:
        return parse_json(text)
    except ValueError:
        pass
    try:
        return parse_json(base64.b64decode(text + "=" * (-len(text) % 4), validate=True))
    except (ValueError, binascii.Error):
        return None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _decimal(value: Any) -> RGBColour | None:
    n = _int(value)
    return None if n is None or not 0 <= n <= 0xFFFFFF else RGBColour.from_decimal(n)


def colour(raw: str | None) -> RGBColour | None:
    """A context's colour from its report, ``{"rgb_color": <0xRRGGBB>}``."""
    obj = _json(raw)
    return _decimal(obj.get("rgb_color")) if isinstance(obj, dict) else None


def palette(raw: str | None) -> tuple[RGBColour, ...]:
    """The palette from its report, ``[{"color": <0xRRGGBB>}, …]``; unreadable entries
    dropped."""
    obj = _json(raw)
    if not isinstance(obj, list):
        return ()
    found = (_decimal(e.get("color")) if isinstance(e, dict) else None for e in obj)
    return tuple(c for c in found if c is not None)


def themes(raw: str | None) -> tuple[DynamicTheme, ...]:
    """The themes from their report, ``[{"name", "mode", "speed", "colors"}, …]``, in
    order; an entry that does not read stops the list, so places stay those the device
    counts."""
    obj = _json(raw)
    if not isinstance(obj, list):
        return ()
    out: list[DynamicTheme] = []
    for entry in obj:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            break
        speed = _int(entry.get("speed"))
        raw_colours = entry.get("colors")
        if speed is None or not isinstance(raw_colours, list):
            break
        colours = tuple(c for c in map(_decimal, raw_colours) if c is not None)
        mode = _int(entry.get("mode"))
        effect = ThemeEffect(mode) if mode in {e.value for e in ThemeEffect} else None
        out.append(DynamicTheme(entry["name"], effect, speed, colours))
    return tuple(out)


def nearest(target: RGBColour, choices: tuple[RGBColour, ...]) -> RGBColour | None:
    """The colour of ``choices`` closest to ``target`` (squared RGB distance); None
    for none."""
    if not choices:
        return None
    return min(
        choices,
        key=lambda c: (
            (c.red - target.red) ** 2 + (c.green - target.green) ** 2 + (c.blue - target.blue) ** 2
        ),
    )


def _enum(cls: type[IntEnum], raw: str | None) -> Any:
    try:
        return cls(int(raw)) if raw is not None else None
    except ValueError:
        return None


def context_lighting(context: LightingContext, params: Mapping[int, str]) -> ContextLighting:
    """``context``'s lighting from the reported ``params`` (id -> value)."""
    ids = _PARAMS[context]
    theme: int | None
    try:
        theme = int(params[ids.dynamic]) if ids.dynamic in params else None
    except ValueError:
        theme = None
    return ContextLighting(
        mode=_enum(LightingMode, params.get(ids.mode)),
        daily=_enum(DailyLighting, params.get(ids.daily)),
        colour=colour(params.get(ids.colour)),
        theme=theme,
    )


def read_params() -> tuple[int, ...]:
    """Every parameter the lighting reads."""
    ids = [PALETTE_PARAM, THEMES_PARAM]
    for p in _PARAMS.values():
        ids += [p.mode, p.daily, p.colour, p.dynamic]
    return tuple(ids)


def lighting(params: Mapping[int, str]) -> WallLighting:
    """The whole lighting from the reported ``params``."""
    return WallLighting(
        palette=palette(params.get(PALETTE_PARAM)),
        themes=themes(params.get(THEMES_PARAM)),
        contexts=MappingProxyType({c: context_lighting(c, params) for c in LightingContext}),
    )


def daily_recipe(context: LightingContext, daily: DailyLighting) -> tuple[Recipe, dict[int, str]]:
    """The schedule or motion daily white, as bropat sends it, and the parameters it sets
    (the value and the context's mode). The manual one goes through the eufy app's own
    setting (:data:`MANUAL_DAILY_SETTING`)."""
    if context is LightingContext.MANUAL:
        raise ValueError("the manual daily white is the eufy app's own setting")
    ids = _PARAMS[context]
    recipe = Recipe(
        identifier=f"wall_light_{context}_daily",
        cmd=RecipeCommand.DOORBELL_PAYLOAD,
        sub_cmd=ids.daily,
        data=int(daily),
    )
    return recipe, {ids.daily: str(int(daily)), ids.mode: str(int(LightingMode.DAILY))}


def mode_set_by_daily(context: LightingContext) -> dict[int, str]:
    """The mode parameter a daily white write sets for ``context``."""
    return {_PARAMS[context].mode: str(int(LightingMode.DAILY))}


def theme_recipe(context: LightingContext, theme: int, count: int) -> tuple[Recipe, dict[int, str]]:
    """``context``'s theme at place ``theme`` of a list of ``count``, as bropat sends it,
    and the parameters it sets. ``ValueError`` outside the list."""
    if type(theme) is not int or not 0 <= theme < count:
        raise ValueError(f"a theme is a place 0 to {count - 1} in the theme list, not {theme!r}")
    ids = _PARAMS[context]
    recipe = Recipe(
        identifier=f"wall_light_{context}_dynamic",
        cmd=RecipeCommand.DOORBELL_PAYLOAD,
        sub_cmd=ids.dynamic,
        data=theme,
    )
    return recipe, {ids.dynamic: str(theme), ids.mode: str(int(LightingMode.DYNAMIC))}
