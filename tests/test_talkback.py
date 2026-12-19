"""Talkback and quick replies at an E340 doorbell (T8214), against the fake HomeBase."""

from __future__ import annotations

import struct
from collections.abc import AsyncIterator

import pytest

from anker_eufy_security import talkback
from anker_eufy_security.cloud.models import CloudDevice
from anker_eufy_security.exceptions import UnsupportedError
from anker_eufy_security.p2p.messages import decode_json_payload
from anker_eufy_security.p2p.session import P2PCredentials, StationSession
from anker_eufy_security.station import Station
from anker_eufy_security.testing import SYNTHETIC, FakeQuickResponses
from anker_eufy_security.testing.station import FakeStation

_DOORBELL_SN = "T8214P0000000001"
_CHANNEL = 1
STATION = CloudDevice(
    device_sn=SYNTHETIC.station_sn,
    device_type=18,
    name="Home Base",
    p2p_did=SYNTHETIC.did,
    main_sw_version="3.8.7.4",
)
DOORBELL = CloudDevice(
    device_sn=_DOORBELL_SN,
    device_type=94,
    name="Door",
    station_sn=SYNTHETIC.station_sn,
    channel=_CHANNEL,
)
CAMERA = CloudDevice(
    device_sn=SYNTHETIC.camera_sn,
    device_type=19,
    name="Front",
    station_sn=SYNTHETIC.station_sn,
    channel=0,
)


def _adts(body: bytes) -> bytes:
    length = 7 + len(body)
    return (
        bytes(
            [0xFF, 0xF1, 0x50, 0x80 | (length >> 11), (length >> 3) & 0xFF, (length & 7) << 5, 0xFC]
        )
        + body
    )


@pytest.fixture
async def fake() -> AsyncIterator[FakeStation]:
    station = FakeStation()
    station.params[_CHANNEL] = station.params.pop(0)
    station.reply_to_settings = True
    station.quick_responses[_CHANNEL] = FakeQuickResponses(channel=_CHANNEL)
    await station.start()
    yield station
    station.stop()


@pytest.fixture
async def station(fake: FakeStation) -> AsyncIterator[Station]:
    async def credentials(*, refresh: bool, cipher_id: int | None = None) -> P2PCredentials:
        return P2PCredentials(SYNTHETIC.account_id, "user", fake.ecc_private_key_hex)

    session = StationSession(
        SYNTHETIC.station_sn, credentials, host="127.0.0.1", port=fake.discovery_port
    )
    st = Station(STATION, session, sub_devices=[DOORBELL, CAMERA])
    await st.async_update()
    yield st
    await st.async_close()


def test_an_audio_frame_is_the_xzyh_1301_layout() -> None:
    adts = b"\xff\xf1\x01\x02"
    payload = b"\x04\x00\x00\x00\x00\x00\x02\x00\x80\x00\x00\x00\x00\x00\x00\x00" + adts
    assert talkback.audio_frame(adts, channel=1, seq=2, timestamp=128) == (
        b"XZYH"
        + b"\x15\x05"
        + struct.pack("<I", len(payload))
        + b"\x02\x00\x01\x00\x00\x00"
        + payload
    )


def _talk_commands(fake: FakeStation) -> list[object]:
    """The ``commandType`` of each talkback start and stop the fake received."""
    return [
        (decode_json_payload(body) or {}).get("commandType") for *_, body in fake.talkback_commands
    ]


def _audio_sent(adts: bytes, *, seq: int, timestamp: int) -> tuple[int, bytes]:
    """``(channel, payload)`` of the talkback audio frame the fake records for ``adts``."""
    whole = talkback.audio_frame(adts, channel=_CHANNEL, seq=seq, timestamp=timestamp)
    return _CHANNEL, whole[-(16 + len(adts)) :]


def test_adts_frames_split_a_stream_and_refuse_junk() -> None:
    first, second = _adts(b"a" * 10), _adts(b"b" * 20)
    assert talkback.adts_frames(first + second) == [first, second]
    with pytest.raises(ValueError, match="ADTS"):
        talkback.adts_frames(b"not audio at all")


async def test_talk_starts_sends_paced_frames_and_ends_on_the_doorbells_channel(
    station: Station, fake: FakeStation
) -> None:
    waited: list[float] = []
    now = [0.0]

    async def sleep(seconds: float) -> None:
        waited.append(seconds)
        now[0] += seconds

    frames = [_adts(bytes([n])) for n in range(3)]
    await station.async_talk(_DOORBELL_SN, frames, clock=lambda: now[0], sleep=sleep)

    assert _talk_commands(fake) == [1001, 1002]
    assert {channel for _, channel, _ in fake.talkback_commands} == {_CHANNEL}
    assert fake.talkback_audio == [
        _audio_sent(frame, seq=n, timestamp=n * 64) for n, frame in enumerate(frames)
    ]
    assert sum(waited) == pytest.approx(3 * 1024 / 16000)


def test_the_cap_is_60_seconds_of_64_ms_frames() -> None:
    assert talkback.MAX_FRAMES == 937


async def test_talk_sends_at_most_the_capped_frames(
    station: Station, fake: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A small cap, so the test sends no unpaced burst of 937 frames.
    monkeypatch.setattr(talkback, "MAX_FRAMES", 5)

    async def sleep(_seconds: float) -> None:
        return None

    await station.async_talk(_DOORBELL_SN, [_adts(b"x")] * 20, clock=lambda: 0.0, sleep=sleep)
    assert len(fake.talkback_audio) == 5
    assert _talk_commands(fake) == [1001, 1002]


async def test_talk_and_quick_replies_are_only_for_a_doorbell_that_has_them(
    station: Station, fake: FakeStation
) -> None:
    with pytest.raises(UnsupportedError):
        await station.async_talk(SYNTHETIC.camera_sn, [_adts(b"x")])
    with pytest.raises(UnsupportedError):
        await station.async_play_quick_response(SYNTHETIC.camera_sn, 1)
    assert fake.talkback_audio == []


async def test_a_quick_reply_sends_its_id_on_the_doorbells_channel(
    station: Station, fake: FakeStation
) -> None:
    """The E340's play as verified behind a HomeBase 3: ECB 1706 with the id."""
    await station.async_play_quick_response(_DOORBELL_SN, 3)
    assert (1706, _CHANNEL, 3) in fake.ecb_received


@pytest.mark.parametrize("reply", [256, 1000, 2**31 - 1])
async def test_a_recorded_reply_id_above_255_is_sent(
    station: Station, fake: FakeStation, reply: int
) -> None:
    """A recorded reply's id is a 32-bit int, as the eufy app reads it."""
    await station.async_play_quick_response(_DOORBELL_SN, reply)
    assert (1706, _CHANNEL, reply) in fake.ecb_received


def test_the_old_e340_only_quick_reply_is_gone(station: Station) -> None:
    """Quick replies follow each model's thing description, not a fixed model list."""
    assert not hasattr(station, "async_quick_response")
