"""Which live open the app's handler sends for a product, per connect type (generated data).

``_live_open_data.py`` is written by ``scripts/gen_live_open.py`` from the product
handlers the eufy app runs: for each product and connect type, the library's open whose
recipe equals the handler's, or none; and behind a station, the stop the handler sends
after that open. A product the table does not list (no cached
handler, or no ``open_live_stream`` action) has no recorded open. Where the station runs
the HomeBase platform firmware (:func:`~.recipes.is_hb_platform`) the entries the
handler changes there apply. Pure lookups: no I/O.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final

from ..exceptions import UnsupportedError
from ._live_open_data import (
    APP_VERSION,
    LIVE_OPEN,
    LIVE_OPEN_HB_PLATFORM,
    LIVE_STOP,
    LIVE_STOP_HB_PLATFORM,
)
from .recipes import ConnectType, Recipe, is_hb_platform, open_live_stream_nvr


class LiveOpen(StrEnum):
    """A live open the library sends exactly as a product's handler describes it."""

    STATION = "station"
    """1350/1003 ``DeviceMsgBean`` with the plain payload
    (:func:`~.recipes.open_live_stream_station`); to a HomeBase 3 the library sends the
    app's T8030 fields as well, as the app's live player adds them."""
    STATION_V5 = "station_v5"
    """:attr:`STATION` whose command object carries ``mValue5`` 5 instead of 0."""
    SINGLE = "single"
    """1700 with sub-command 1000 and ``extValue`` (:func:`~.recipes.open_live_stream_single`).
    Behind a station it goes on the station's session with the camera's channel."""
    SINGLE_NO_EXT = "single_no_ext"
    """1700 with sub-command 1000, without ``extValue``."""
    BARE = "bare"
    """Bare 1003 frame carrying the channel (u32le) and the stream key
    (:func:`~.recipes.open_live_stream_bare`). Standalone it stops with a bare 1004 of
    four zero bytes; behind a station it goes on the station's session with the camera's
    channel and stops as :class:`LiveStop` records."""
    NVR = "nvr"
    """1350/1003 ``DeviceMsgBean`` with the multi-camera payload that names the view
    (:func:`~.recipes.open_live_stream_nvr`; the lenses and layout from
    :mod:`.live_view`)."""
    NVR_LENS = "nvr_lens"
    """:attr:`NVR` whose ``camera_type`` names the moving lens of a one-lens view. Told
    apart from :attr:`NVR` behind a HomeBase 3 only, where the view reaches the handler;
    elsewhere the two send the same body and the table records :attr:`NVR`."""
    NVR_VIEW_MODE = "nvr_view_mode"
    """:attr:`NVR` whose payload names view mode -1 where the live player's input names
    none (or 0). Told apart from :attr:`NVR` where the player sends no view (behind a
    station other than a HomeBase 3); where it sends one the two send the same body and
    the table records :attr:`NVR`."""


NVR_OPENS: Final = frozenset({LiveOpen.NVR, LiveOpen.NVR_LENS, LiveOpen.NVR_VIEW_MODE})
"""The multi-camera opens."""

STATION_OPENS: Final[Mapping[LiveOpen, int]] = MappingProxyType(
    {LiveOpen.STATION: 0, LiveOpen.STATION_V5: 5}
)
"""The 1350/1003 plain-payload opens and the ``mValue5`` each sends."""


class LiveStop(StrEnum):
    """The stop a product's handler sends after its open behind a station."""

    BARE = "bare"
    """A bare 1004 frame whose body is the camera's channel (u32)."""
    STATION = "station"
    """A 1350 ``DeviceMsgBean`` of cmd 1004 naming the camera's channel."""


def _opens(
    rows: Mapping[str, Mapping[str, str | None]],
) -> Mapping[str, Mapping[ConnectType, LiveOpen | None]]:
    return MappingProxyType(
        {
            code: MappingProxyType(
                {ConnectType(k): None if m is None else LiveOpen(m) for k, m in modes.items()}
            )
            for code, modes in rows.items()
        }
    )


def _stops(
    rows: Mapping[str, Mapping[str, str | None]],
) -> Mapping[str, Mapping[ConnectType, LiveStop | None]]:
    return MappingProxyType(
        {
            code: MappingProxyType(
                {ConnectType(k): None if s is None else LiveStop(s) for k, s in stops.items()}
            )
            for code, stops in rows.items()
        }
    )


_TABLE: Final = _opens(LIVE_OPEN)
_STOPS: Final = _stops(LIVE_STOP)
_PLATFORM_TABLE: Final = _opens(LIVE_OPEN_HB_PLATFORM)
_PLATFORM_STOPS: Final = _stops(LIVE_STOP_HB_PLATFORM)


def multi_camera_open(mode: LiveOpen, *, channel: int, player: Mapping[str, Any]) -> Recipe:
    """The multi-camera open ``mode`` (one of :data:`NVR_OPENS`) of the camera on ``channel``
    for the live player's input ``player`` (:func:`~.recipes.open_live_stream_nvr`). Raises
    :class:`~..exceptions.UnsupportedError` for another open."""
    if mode not in NVR_OPENS:
        raise UnsupportedError(f"the {mode.value} live open is not a multi-camera open")
    return open_live_stream_nvr(
        channel=channel,
        player=player,
        camera_type_from_lens=mode is LiveOpen.NVR_LENS,
        default_view_mode=mode is LiveOpen.NVR_VIEW_MODE,
    )


def app_version() -> str:
    """The eufy app build whose handlers the table was generated from."""
    return APP_VERSION


def has_live_open(product_code: str | None) -> bool:
    """Whether the table lists ``product_code`` (its handler has a live open)."""
    return product_code is not None and product_code.upper() in _TABLE


def _lookup(
    base: Mapping[str, Mapping[ConnectType, Any]],
    platform: Mapping[str, Mapping[ConnectType, Any]],
    product_code: str | None,
    connect: ConnectType,
    station_firmware: str | None,
) -> Any:
    if product_code is None:
        return None
    code = product_code.upper()
    changed = platform.get(code, {}) if is_hb_platform(station_firmware) else {}
    return changed[connect] if connect in changed else base.get(code, {}).get(connect)


def live_open(
    product_code: str | None, connect: ConnectType, *, station_firmware: str | None = None
) -> LiveOpen | None:
    """The open the handler of ``product_code`` sends under ``connect``, the station
    running ``station_firmware`` (None: unknown); None when the product is not listed or
    its handler sends an open the library does not implement (see :func:`has_live_open`
    to tell the two apart)."""
    mode: LiveOpen | None = _lookup(
        _TABLE, _PLATFORM_TABLE, product_code, connect, station_firmware
    )
    return mode


def live_stop(
    product_code: str | None, connect: ConnectType, *, station_firmware: str | None = None
) -> LiveStop | None:
    """The stop the handler of ``product_code`` sends after its open behind a
    ``connect`` station running ``station_firmware``; None where it sends no open there,
    or a stop the library does not implement."""
    stop: LiveStop | None = _lookup(
        _STOPS, _PLATFORM_STOPS, product_code, connect, station_firmware
    )
    return stop


def library_live_open(
    product_code: str | None,
    connect: ConnectType,
    *,
    over_webrtc: bool,
    station_firmware: str | None = None,
) -> LiveOpen | None:
    """The open the library sends for ``product_code`` under ``connect``: none where the
    eufy app streams the device over WebRTC (``over_webrtc``, from
    :func:`~.webrtc.app_uses_webrtc`), else the handler's (:func:`live_open`) where the
    library can send it there. On its own session (``SINGLE``) every :class:`LiveOpen`;
    behind a station of any kind the :data:`STATION_OPENS`, and a 1700, bare 1003 or
    multi-camera open where the library sends the handler's stop there
    (:func:`live_stop`): on the station's session, with the camera's channel in the frame
    header, as the eufy app sends it. None otherwise. ``station_firmware`` is the
    firmware of the station the device is reached through (None: unknown)."""
    if over_webrtc:
        return None
    mode = live_open(product_code, connect, station_firmware=station_firmware)
    if connect is ConnectType.SINGLE or mode in STATION_OPENS:
        return mode
    if mode is None or live_stop(product_code, connect, station_firmware=station_firmware) is None:
        return None
    return mode
