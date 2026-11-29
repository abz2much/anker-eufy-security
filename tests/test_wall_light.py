"""The Wall Light Cam S100 (T84A1)'s lighting: daily white and dynamic themes for each of
its three contexts, its colour and palette read only (bropat's eufy-security-client, MIT)."""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator
from typing import Final

import pytest

from anker_eufy_security.cloud.models import CloudDevice
from anker_eufy_security.devices import wall_light
from anker_eufy_security.devices.recipes import Recipe, RecipeCommand
from anker_eufy_security.devices.wall_light import (
    DailyLighting,
    DynamicTheme,
    LightingContext,
    LightingMode,
    RGBColour,
)
from anker_eufy_security.exceptions import UnsupportedError
from anker_eufy_security.p2p.did import static_key
from anker_eufy_security.p2p.messages import STANDALONE_RECEIPT_LEN
from anker_eufy_security.p2p.session import P2PCredentials, StationSession
from anker_eufy_security.station import Station, station_block_aliases
from anker_eufy_security.testing import SYNTHETIC
from anker_eufy_security.testing.station import FakeStation

WALL_SN: Final = "T84A1P2000000001"
PALETTE: Final = [{"color": 16760832}, {"color": 16744448}, {"color": 9983}]
THEMES: Final = [
    {"name": "Aurora", "mode": 1, "id": 0, "speed": 4000, "colors": [65321, 65468]},
    {"name": "Let's Party", "mode": 2, "id": 2, "speed": 500, "colors": [16718080]},
]


def _b64(obj: object) -> str:
    return base64.b64encode(json.dumps(obj).encode()).decode()


# ── the wire and the values ────────────────────────────────────────────────


def test_a_1700_recipe_can_carry_a_bare_number_as_its_data() -> None:
    recipe = Recipe(identifier="x", cmd=RecipeCommand.DOORBELL_PAYLOAD, sub_cmd=6366, data=2)
    assert recipe.plaintext() == b'{"commandType":6366,"data":2}'


def test_a_colour_reads_from_json_text_or_base64_json() -> None:
    orange = RGBColour(255, 65, 0)
    assert wall_light.colour('{"rgb_color": 16728320}') == orange
    assert wall_light.colour(_b64({"rgb_color": 16728320})) == orange
    assert orange.hex == "#ff4100"
    for junk in (None, "", "12", "not json", '{"rgb": 1}', '{"rgb_color": "x"}'):
        assert wall_light.colour(junk) is None


def test_the_palette_and_themes_read_in_order() -> None:
    assert wall_light.palette(json.dumps(PALETTE)) == (
        RGBColour.from_decimal(16760832),
        RGBColour.from_decimal(16744448),
        RGBColour.from_decimal(9983),
    )
    assert wall_light.palette(_b64(PALETTE)) == wall_light.palette(json.dumps(PALETTE))
    assert wall_light.themes(json.dumps(THEMES)) == (
        DynamicTheme(
            "Aurora",
            wall_light.ThemeEffect.FADE,
            4000,
            (RGBColour.from_decimal(65321), RGBColour.from_decimal(65468)),
        ),
        DynamicTheme(
            "Let's Party", wall_light.ThemeEffect.BLINK, 500, (RGBColour.from_decimal(16718080),)
        ),
    )
    assert wall_light.palette("[]") == ()
    assert wall_light.themes("{}") == ()


def test_the_nearest_palette_colour() -> None:
    choices = wall_light.palette(json.dumps(PALETTE))
    assert wall_light.nearest(RGBColour(0, 40, 250), choices) == RGBColour.from_decimal(9983)
    assert wall_light.nearest(RGBColour(1, 2, 3), ()) is None


# ── the station ────────────────────────────────────────────────────────────


@pytest.fixture
async def fake() -> AsyncIterator[FakeStation]:
    # A standalone device's one block, under its device type (151), as a real one sends.
    station = FakeStation(receipt_len=STANDALONE_RECEIPT_LEN, params={151: {}})
    station.serial = WALL_SN
    station.static_key = static_key(WALL_SN, station.did)
    for block in (station.params[151],):
        block |= {
            6381: "2",
            6382: "0",
            6383: "1",
            6361: "1",
            6367: "2",
            6373: "0",
            6366: "1",
            6372: "0",
            6378: "0",
            6384: _b64({"rgb_color": 16760832}),
            6385: '{"rgb_color": 9983}',
            6379: _b64(PALETTE),
            6380: json.dumps(THEMES),
        }
    await station.start()
    yield station
    station.stop()


def _device(serial: str = WALL_SN, device_type: int = 151) -> CloudDevice:
    return CloudDevice(
        device_sn=serial,
        device_type=device_type,
        name="Wall",
        p2p_did=SYNTHETIC.did,
        station_sn=serial,
    )


@pytest.fixture
async def wall(fake: FakeStation) -> AsyncIterator[Station]:
    async def credentials(*, refresh: bool, cipher_id: int | None = None) -> P2PCredentials:
        return P2PCredentials(SYNTHETIC.account_id, "Nick", fake.ecc_private_key_hex)

    device = _device()
    session = StationSession(
        WALL_SN,
        credentials,
        host="127.0.0.1",
        port=fake.discovery_port,
        block_aliases=station_block_aliases(device),
        expect_channels={0},
    )
    station = Station(device, session)
    await station.async_update()
    yield station
    await station.async_close()


async def test_the_wall_light_reads_each_contexts_lighting(wall: Station) -> None:
    state = wall.wall_lighting(WALL_SN)
    assert state is not None
    assert state.palette == wall_light.palette(json.dumps(PALETTE))
    assert [t.name for t in state.themes] == ["Aurora", "Let's Party"]
    manual = state.contexts[LightingContext.MANUAL]
    assert (manual.mode, manual.daily, manual.theme) == (
        LightingMode.DYNAMIC,
        DailyLighting.WARM,
        1,
    )
    assert manual.colour == RGBColour.from_decimal(16760832)
    schedule = state.contexts[LightingContext.SCHEDULE]
    assert (schedule.mode, schedule.daily, schedule.colour) == (
        LightingMode.DAILY,
        DailyLighting.VERY_WARM,
        RGBColour.from_decimal(9983),
    )
    motion = state.contexts[LightingContext.MOTION]
    assert (motion.mode, motion.colour) == (LightingMode.COLOURED, None)


async def test_daily_white_is_sent_as_bropat_sends_it_and_sets_the_mode(
    wall: Station, fake: FakeStation
) -> None:
    await wall.async_set_wall_daily_lighting(WALL_SN, LightingContext.SCHEDULE, DailyLighting.WARM)
    await wall.async_set_wall_daily_lighting(WALL_SN, LightingContext.MOTION, DailyLighting.COLD)
    assert fake.doorbell_payloads[-2:] == [
        {"commandType": 6367, "data": 1},
        {"commandType": 6373, "data": 0},
    ]
    state = wall.wall_lighting(WALL_SN)
    assert state is not None
    motion = state.contexts[LightingContext.MOTION]
    assert (motion.mode, motion.daily) == (LightingMode.DAILY, DailyLighting.COLD)


async def test_manual_daily_white_uses_the_eufy_apps_own_write(
    wall: Station, fake: FakeStation
) -> None:
    await wall.async_set_wall_daily_lighting(WALL_SN, LightingContext.MANUAL, DailyLighting.COLD)
    assert fake.doorbell_payloads[-1] == {"commandType": 6361, "data": {"value": 0, "data": 0}}
    state = wall.wall_lighting(WALL_SN)
    assert state is not None
    manual = state.contexts[LightingContext.MANUAL]
    assert (manual.mode, manual.daily) == (LightingMode.DAILY, DailyLighting.COLD)


async def test_a_theme_is_picked_by_its_place_in_the_list(wall: Station, fake: FakeStation) -> None:
    await wall.async_set_wall_dynamic_lighting(WALL_SN, LightingContext.MOTION, 1)
    assert fake.doorbell_payloads[-1] == {"commandType": 6378, "data": 1}
    state = wall.wall_lighting(WALL_SN)
    assert state is not None
    motion = state.contexts[LightingContext.MOTION]
    assert (motion.mode, motion.theme) == (LightingMode.DYNAMIC, 1)


@pytest.mark.parametrize("theme", [-1, 2, True])
async def test_a_theme_outside_the_list_is_refused_unsent(
    wall: Station, fake: FakeStation, theme: int
) -> None:
    sent = len(fake.doorbell_payloads)
    with pytest.raises(ValueError, match="theme"):
        await wall.async_set_wall_dynamic_lighting(WALL_SN, LightingContext.MANUAL, theme)
    assert len(fake.doorbell_payloads) == sent


async def test_no_mode_command_is_ever_sent(wall: Station, fake: FakeStation) -> None:
    await wall.async_set_wall_daily_lighting(WALL_SN, LightingContext.SCHEDULE, DailyLighting.WARM)
    await wall.async_set_wall_dynamic_lighting(WALL_SN, LightingContext.SCHEDULE, 0)
    assert not {p["commandType"] for p in fake.doorbell_payloads} & {6381, 6382, 6383}


def test_only_the_t84a1_has_wall_lighting() -> None:
    assert wall_light.has_wall_lighting("T84A1")
    assert not wall_light.has_wall_lighting("T8423")


async def test_another_model_is_refused(wall: Station) -> None:
    assert wall.wall_lighting(SYNTHETIC.camera_sn) is None
    with pytest.raises(UnsupportedError):
        await wall.async_set_wall_dynamic_lighting(SYNTHETIC.camera_sn, LightingContext.MANUAL, 0)
