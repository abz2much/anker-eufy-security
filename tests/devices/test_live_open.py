"""The generated live-open table (devices/_live_open_data.py)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from anker_eufy_security.devices import live_open
from anker_eufy_security.devices.live_open import (
    STATION_OPENS,
    LiveOpen,
    LiveStop,
    has_live_open,
    library_live_open,
    live_stop,
)
from anker_eufy_security.devices.recipes import PARENT_CONNECT_TYPES, ConnectType, is_hb_platform
from anker_eufy_security.exceptions import UnsupportedError

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".work" / "cache" / "things_all"


def test_every_product_lists_every_connect_type() -> None:
    kinds = {ConnectType.SINGLE, *PARENT_CONNECT_TYPES.values()}
    table = live_open._TABLE
    assert table
    for code, modes in table.items():
        assert code == code.upper()
        assert set(modes) == kinds, code


@pytest.mark.parametrize(
    ("code", "connect", "mode"),
    [
        # the golden cases (tests/fixtures/thing_models)
        ("T8170", ConnectType.SINGLE, LiveOpen.SINGLE),
        ("T8410", ConnectType.SINGLE, LiveOpen.SINGLE_NO_EXT),
        ("T8410C", ConnectType.SINGLE, LiveOpen.SINGLE_NO_EXT),
        # eufy app 6.1.61's handlers: the multi-camera open behind any station
        ("T8113", ConnectType.HB2, LiveOpen.NVR),
        ("T8142", ConnectType.HB2, LiveOpen.NVR),
        ("T8160", ConnectType.HB3, LiveOpen.NVR),
        ("T8162", ConnectType.HB3, LiveOpen.NVR),
        # a standalone product whose handler sends the station open
        ("T8213", ConnectType.SINGLE, LiveOpen.STATION),
        # a standalone doorbell whose handler sends bare 1003 with cryptoKey
        ("T8203", ConnectType.SINGLE, LiveOpen.BARE),
        # the station open with mValue5 5, standalone and behind a station
        ("T8420", ConnectType.SINGLE, LiveOpen.STATION_V5),
        ("T8420", ConnectType.HB2, LiveOpen.STATION_V5),
        ("T8420", ConnectType.HB3, LiveOpen.STATION_V5),
        # a Wi-Fi camera whose handler keeps its 1700 open behind a station
        ("T8400", ConnectType.HB2, LiveOpen.SINGLE_NO_EXT),
        # the multi-camera open; behind a HomeBase 3 the form naming the moving lens
        ("T8172", ConnectType.HB3, LiveOpen.NVR_LENS),
        ("T8172", ConnectType.HB2, LiveOpen.NVR),
        ("T8215", ConnectType.HB3, LiveOpen.NVR),
        # the multi-camera open whose handler adds view mode -1 where the player names none
        ("T8217", ConnectType.HB2, LiveOpen.NVR_VIEW_MODE),
        ("T8217", ConnectType.M8025, LiveOpen.NVR_VIEW_MODE),
        ("T8217", ConnectType.HB3, LiveOpen.NVR),
        # an open the library does not implement (the handler's own standalone open)
        ("T8172", ConnectType.SINGLE, None),
    ],
)
def test_the_handlers_open(code: str, connect: ConnectType, mode: LiveOpen | None) -> None:
    assert live_open.live_open(code, connect) is mode
    assert live_open.live_open(code.lower(), connect) is mode


def test_the_library_sends_a_1700_open_on_its_own_session_and_behind_a_homebase() -> None:
    assert (
        library_live_open("T8400", ConnectType.SINGLE, over_webrtc=False) is LiveOpen.SINGLE_NO_EXT
    )
    assert library_live_open("T8400", ConnectType.HB3, over_webrtc=False) is LiveOpen.SINGLE_NO_EXT
    assert library_live_open("T8400", ConnectType.HB2, over_webrtc=False) is LiveOpen.SINGLE_NO_EXT
    assert library_live_open("T8600", ConnectType.HB3, over_webrtc=False) is LiveOpen.SINGLE_NO_EXT
    assert library_live_open("T8113", ConnectType.HB2, over_webrtc=False) is LiveOpen.NVR
    assert library_live_open("T8213", ConnectType.SINGLE, over_webrtc=False) is LiveOpen.STATION
    assert library_live_open("T8203", ConnectType.SINGLE, over_webrtc=False) is LiveOpen.BARE


@pytest.mark.parametrize("connect", [ConnectType.SINGLE, ConnectType.HB2, ConnectType.HB3])
def test_the_library_sends_the_station_open_with_mvalue5_wherever_the_station_open(
    connect: ConnectType,
) -> None:
    assert library_live_open("T8420", connect, over_webrtc=False) is LiveOpen.STATION_V5
    assert STATION_OPENS == {LiveOpen.STATION: 0, LiveOpen.STATION_V5: 5}


def test_the_library_sends_the_multi_camera_open_behind_a_homebase() -> None:
    assert library_live_open("T8172", ConnectType.HB3, over_webrtc=False) is LiveOpen.NVR_LENS
    assert library_live_open("T8172", ConnectType.HB2, over_webrtc=False) is LiveOpen.NVR
    assert library_live_open("T8172", ConnectType.HB3, over_webrtc=True) is None


@pytest.mark.parametrize(
    ("code", "connect", "mode"),
    [
        ("T8400", ConnectType.M8025, LiveOpen.SINGLE_NO_EXT),
        ("T8223", ConnectType.M8025, LiveOpen.SINGLE),
        ("T8172", ConnectType.M8025, LiveOpen.NVR),
        ("T8530", ConnectType.M8025, LiveOpen.BARE),
        ("T8400", ConnectType.HB1, LiveOpen.SINGLE_NO_EXT),
        ("T8172", ConnectType.M8021, LiveOpen.NVR),
    ],
)
def test_the_library_sends_the_handlers_open_behind_any_station_kind(
    code: str, connect: ConnectType, mode: LiveOpen
) -> None:
    assert live_stop(code, connect) is not None
    assert library_live_open(code, connect, over_webrtc=False) is mode


def test_behind_a_station_the_library_sends_every_open_whose_stop_is_recorded() -> None:
    kinds = set()
    for code, modes in live_open._TABLE.items():
        for connect, mode in modes.items():
            if connect is ConnectType.SINGLE:
                continue
            sent = mode in STATION_OPENS or live_stop(code, connect) is not None
            assert library_live_open(code, connect, over_webrtc=False) is (mode if sent else None)
            if sent and mode not in STATION_OPENS:
                kinds.add(connect)
    assert {ConnectType.HB1, ConnectType.HB2, ConnectType.HB3, ConnectType.M8025} <= kinds


def test_no_1700_open_behind_a_station_without_the_handlers_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(live_open, "_STOPS", {"T8400": {ConnectType.M8025: None}})
    assert live_open.live_open("T8400", ConnectType.M8025) is LiveOpen.SINGLE_NO_EXT
    assert library_live_open("T8400", ConnectType.M8025, over_webrtc=False) is None


@pytest.mark.parametrize(
    ("code", "connect"),
    [
        ("T8224", ConnectType.HB3),  # a 1700 open behind a station
        ("T8113", ConnectType.HB2),  # the station open
        ("T8400", ConnectType.SINGLE),  # on its own session
    ],
)
def test_no_open_where_the_app_streams_over_webrtc(code: str, connect: ConnectType) -> None:
    assert library_live_open(code, connect, over_webrtc=False) is not None
    assert library_live_open(code, connect, over_webrtc=True) is None


@pytest.mark.parametrize(
    ("code", "connect", "stop"),
    [
        ("T8600", ConnectType.HB3, LiveStop.STATION),
        ("T8400", ConnectType.HB3, LiveStop.STATION),
        ("T8200X", ConnectType.HB3, LiveStop.STATION),
        ("T8400", ConnectType.HB2, LiveStop.BARE),
        ("T8172", ConnectType.HB3, LiveStop.STATION),
        ("T8172", ConnectType.HB2, LiveStop.BARE),
        ("T8215", ConnectType.HB3, LiveStop.BARE),
        ("T8160", ConnectType.HB3, LiveStop.STATION),
        ("T8160", ConnectType.M8025, LiveStop.STATION),
        ("T8160", ConnectType.HB2, LiveStop.BARE),
        ("T8203", ConnectType.HB3, LiveStop.STATION),
        ("T8203", ConnectType.M8025, LiveStop.STATION),
        ("T8420", ConnectType.M8025, LiveStop.STATION),  # station_v5
        ("T8400", ConnectType.SINGLE, None),
        (None, ConnectType.HB3, None),
    ],
)
def test_the_handlers_stop_after_its_open_behind_a_station(
    code: str | None, connect: ConnectType, stop: LiveStop | None
) -> None:
    assert live_stop(code, connect) is stop


@pytest.mark.parametrize(
    ("firmware", "platform"),
    [
        ("4.4.5.0", True),
        ("4.10.0.0", True),
        ("4.4.4.9", False),
        ("3.8.7.4", False),
        ("", False),
        (None, False),
    ],
)
def test_the_homebase_platform_starts_at_firmware_4_4_5_0(
    firmware: str | None, platform: bool
) -> None:
    assert is_hb_platform(firmware) is platform


@pytest.mark.parametrize(
    ("code", "below", "platform"),
    [
        ("T7100", LiveOpen.STATION, LiveOpen.NVR),
        ("T8223", LiveOpen.SINGLE, LiveOpen.NVR),
        ("T8530", LiveOpen.BARE, LiveOpen.NVR),
        ("T8160", LiveOpen.NVR, LiveOpen.NVR),
    ],
)
def test_behind_a_homebase_3_the_open_follows_its_platform_firmware(
    code: str, below: LiveOpen, platform: LiveOpen
) -> None:
    hb3 = ConnectType.HB3
    assert live_open.live_open(code, hb3) is below
    assert live_open.live_open(code, hb3, station_firmware="3.8.7.4") is below
    assert live_open.live_open(code, hb3, station_firmware="4.4.5.0") is platform
    assert library_live_open(code, hb3, over_webrtc=False, station_firmware="4.4.5.0") is platform


@pytest.mark.parametrize("code", ["T8180", "T8223", "T8L60"])
def test_behind_a_homebase_3_the_stop_follows_its_platform_firmware(code: str) -> None:
    assert live_stop(code, ConnectType.HB3) is LiveStop.BARE
    assert live_stop(code, ConnectType.HB3, station_firmware="4.4.5.0") is LiveStop.STATION


def test_the_platform_firmware_changes_nothing_behind_another_station() -> None:
    for code, modes in live_open._TABLE.items():
        for connect in modes:
            if connect is ConnectType.HB3:
                continue
            new = "4.5.0.0"
            assert live_open.live_open(code, connect, station_firmware=new) is modes[connect]
            assert live_stop(code, connect, station_firmware=new) is live_stop(code, connect)


def test_a_stop_is_recorded_for_every_open_behind_a_homebase_3_on_the_platform() -> None:
    for code in live_open._TABLE:
        if live_open.live_open(code, ConnectType.HB3, station_firmware="4.4.5.0") is not None:
            assert live_stop(code, ConnectType.HB3, station_firmware="4.4.5.0") is not None, code


def test_a_stop_is_recorded_for_every_open_behind_a_station() -> None:
    opens = {
        (code, connect)
        for code, modes in live_open._TABLE.items()
        for connect, mode in modes.items()
        if connect is not ConnectType.SINGLE and mode is not None
    }
    stops = {(code, connect) for code, row in live_open._STOPS.items() for connect in row}
    assert opens
    assert stops == opens


def test_an_unlisted_product_has_no_recorded_open() -> None:
    assert not has_live_open("T9999")
    assert not has_live_open(None)
    assert has_live_open("t8172")
    assert live_open.live_open("T9999", ConnectType.SINGLE) is None
    assert live_open.app_version()


def _generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_live_open", ROOT / "scripts" / "gen_live_open.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("value5", "mode"), [(0, LiveOpen.STATION), (5, LiveOpen.STATION_V5), (4, None)]
)
def test_the_generator_tells_the_station_opens_apart_by_mvalue5(
    value5: int, mode: LiveOpen | None
) -> None:
    gen = _generator()
    library = gen._library_recipes(3)
    handler = {**library[LiveOpen.STATION], "params": {**library[LiveOpen.STATION]["params"]}}
    handler["params"]["mValue5"] = value5
    assert gen.classify(handler, library) is mode


@pytest.mark.parametrize(
    ("view_mode", "mode"), [(None, LiveOpen.NVR), (-1, LiveOpen.NVR_VIEW_MODE), (0, None)]
)
def test_the_generator_tells_a_handler_that_adds_a_view_mode_apart(
    view_mode: int | None, mode: LiveOpen | None
) -> None:
    gen = _generator()
    library = gen._library_recipes(3)
    nvr = library[LiveOpen.NVR]
    payload = dict(nvr["params"]["payload"])
    if view_mode is not None:
        payload["view_mode"] = view_mode
    handler = {**nvr, "params": {**nvr["params"], "payload": payload}}
    assert gen.classify(handler, library) is mode


@pytest.mark.parametrize("mode", sorted(live_open.NVR_OPENS))
def test_each_multi_camera_open_is_built_by_its_own_rule(mode: LiveOpen) -> None:
    player = {"userId": "u", "chn_list": '[{"cameraType":0,"sensor":1}]'}
    params = live_open.multi_camera_open(mode, channel=3, player=player).params
    assert params is not None
    payload = params["payload"]
    assert payload["camera_type"] == (1 if mode is LiveOpen.NVR_LENS else 0)
    assert payload.get("view_mode") == (-1 if mode is LiveOpen.NVR_VIEW_MODE else None)


def test_only_a_multi_camera_open_is_built_with_the_view() -> None:
    with pytest.raises(UnsupportedError, match="single"):
        live_open.multi_camera_open(LiveOpen.SINGLE, channel=3, player={})


def test_the_generator_classifies_bare_1003_crypto_key() -> None:
    gen = _generator()
    library = gen._library_recipes(0)
    handler = {"cmd": 1003, "params": {"cryptoKey": gen.KEY}}
    assert gen.classify(handler, library) is LiveOpen.BARE


@pytest.mark.needs_node
@pytest.mark.skipif(not CACHE.is_dir(), reason="needs the private thing-model cache")
def test_the_table_is_what_the_generator_writes() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_live_open.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
