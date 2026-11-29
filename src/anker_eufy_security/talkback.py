"""Talkback and quick replies at a video doorbell (an E340, T8214).

Proven on an E340 behind a HomeBase 3 (26 November 2026), on bropat's wire
(eufy-security-client, MIT): with the doorbell's live stream open, talkback starts with a
1700 ``{"commandType":1001}`` (CMD_START_SPEAK) on the doorbell's channel, each AAC-LC
ADTS frame (16 kHz mono, 1024 samples = 64 ms) goes as an XZYH 1301 (CMD_AUDIO_FRAME)
frame on P2P channel 1 at real time, and a 1700 ``{"commandType":1002}`` (CMD_END_SPEAK)
ends it. A quick reply is the ECB scalar 1706 (QUICK_RESPONSE) with the reply's id on the
doorbell's channel: 1-3 are eufy's built-in replies, 100 and up recorded ones.
"""

from __future__ import annotations

import asyncio
import struct
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Final, cast

from .devices.recipes import Recipe, RecipeCommand
from .exceptions import CommunicationError, UnsupportedError
from .p2p.xzyh import FrameType, encode_frame

if TYPE_CHECKING:
    from .p2p.session import StationSession
    from .p2p.session.media_stream import MediaStream

#: Models whose talkback and quick replies the library sends (proven on an E340).
TALKBACK_MODELS: Final = frozenset({"T8214"})
#: The doorbell's quick-reply command: an ECB scalar of the reply's id.
QUICK_RESPONSE: Final = 1706
#: Reply ids a quick reply takes: 1-3 built in, 100 and up recorded.
QUICK_RESPONSE_IDS: Final = range(1, 256)
START_SPEAK: Final = 1001
END_SPEAK: Final = 1002
#: The P2P channel talkback audio goes on.
AUDIO_CHANNEL: Final = 1
FRAME_SECONDS: Final = 1024 / 16000
FRAME_TIMESTAMP_STEP: Final = 64
MAX_TALK_SECONDS: Final = 60
MAX_FRAMES: Final = int(MAX_TALK_SECONDS / FRAME_SECONDS)


def adts_frames(data: bytes) -> list[bytes]:
    """Split an ADTS AAC stream into frames; ValueError for anything else."""
    frames: list[bytes] = []
    index = 0
    while index < len(data):
        header = data[index : index + 7]
        if len(header) < 7 or header[0] != 0xFF or (header[1] & 0xF0) != 0xF0:
            raise ValueError(f"no ADTS frame at byte {index}")
        length = ((header[3] & 0x03) << 11) | (header[4] << 3) | (header[5] >> 5)
        if length < 7 or index + length > len(data):
            raise ValueError(f"truncated ADTS frame at byte {index}")
        frames.append(data[index : index + length])
        index += length
    return frames


def audio_frame(adts: bytes, *, channel: int, seq: int, timestamp: int) -> bytes:
    """One talkback audio frame: XZYH 1301, subheader ``02 00 <channel> 00 00 00``, then
    the audio length (u32), two zero bytes, the sequence (u16) and the timestamp (u64)."""
    payload = (
        struct.pack("<I", len(adts))
        + b"\x00\x00"
        + struct.pack("<H", seq & 0xFFFF)
        + struct.pack("<Q", timestamp)
        + adts
    )
    return encode_frame(
        FrameType.AUDIO_FRAME, payload, bytes([0x02, 0x00, channel, 0x00, 0x00, 0x00])
    )


def speak_recipe(sub_cmd: int) -> Recipe:
    """The 1700 doorbell payload that starts (1001) or ends (1002) talkback."""
    return Recipe(
        identifier="start_speak" if sub_cmd == START_SPEAK else "end_speak",
        cmd=RecipeCommand.DOORBELL_PAYLOAD,
        sub_cmd=sub_cmd,
    )


async def async_send_talk(
    stream: MediaStream,
    channel: int,
    frames: Sequence[bytes],
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """On the open live ``stream`` of the doorbell on ``channel``: start talkback, send
    ``frames`` (ADTS) at real time, at most :data:`MAX_TALK_SECONDS`, and end it; the end
    always runs."""
    # The stream's own session: a StationSession, typed as its narrower owner.
    session = cast("StationSession", stream._session)
    await session.async_run_recipe(speak_recipe(START_SPEAK), channel=channel)
    try:
        transport = session._transport
        if transport is None:
            raise CommunicationError("the live stream's session has no open link")
        start = clock()
        for index, adts in enumerate(frames[:MAX_FRAMES]):
            transport.send_drw(
                AUDIO_CHANNEL,
                audio_frame(
                    adts, channel=channel, seq=index, timestamp=index * FRAME_TIMESTAMP_STEP
                ),
            )
            delay = start + (index + 1) * FRAME_SECONDS - clock()
            if delay > 0:
                await sleep(delay)
    finally:
        await session.async_run_recipe(speak_recipe(END_SPEAK), channel=channel)


def require_talkback(device_sn: str) -> None:
    """Refuse a device whose talkback and quick replies the library does not send."""
    if device_sn[:5] not in TALKBACK_MODELS:
        raise UnsupportedError(
            "talkback and quick replies are sent only to an E340 doorbell (T8214)",
            device_sn=device_sn,
        )
