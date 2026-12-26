"""The frame form the app's native send functions give each command.

Two functions of the media library build the frames, one per transport. Each switches on
the command id through one jump table: ids that share a target share a frame form. A form is
known by one command it has always held (:data:`PROBES`).
"""

from __future__ import annotations

import struct
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from app_extract import ExtractError

PROBES = {
    "ecb_channel_value": 1400,
    "ecb_station": 1224,
    "ecb_value": 1249,
    "channel_value": 1013,
    "json_text": 1350,
    "string_int": 1215,
    "wrap_1700": 1700,
}
"""Frame form -> a command that is sent in it."""
SENDERS = (
    "_ZN16P2PSessionSender21sendP2PSessionCommandEPciiPvS1_S1_",
    "_ZN10RTCChannel21sendRTCSessionCommandEPKciiPvS2_S2_",
)
"""The two send functions, by the start of their exported name: app 6.1.61 adds parameters,
which lengthen the name."""

_LOAD = 1  # program header: a mapped segment
_DYNSYM = 11  # section header: the exported names

type Word = Callable[[int], int]


@dataclass(frozen=True)
class Frames:
    """Frame form -> its commands, and the JSON-text commands sent on the caller's channel."""

    forms: Mapping[str, frozenset[int]]
    caller_channel: frozenset[int]


def read(library: bytes) -> Frames:
    """The frame forms of the app's media library (an AArch64 ELF file)."""
    try:
        word, functions = _open(library)
    except (struct.error, ValueError, OverflowError) as err:
        raise ExtractError(f"native library: not readable ({err})") from err
    named = {name: [f for f in functions if f.startswith(name)] for name in SENDERS}
    wrong = [name for name, found in named.items() if len(found) != 1]
    if wrong:
        raise ExtractError(
            *(f"native library: {len(named[name])} functions named {name}" for name in wrong)
        )
    found, causes = [], []
    for name in SENDERS:
        try:
            found.append(_frames(word, *functions[named[name][0]]))
        except ExtractError as err:
            causes += [f"native library: {name}: {cause}" for cause in err.causes]
    if causes:
        raise ExtractError(*causes)
    first, second = found
    if first != second:
        raise ExtractError(*_differences(first, second))
    return first


def _open(library: bytes) -> tuple[Word, dict[str, tuple[int, int]]]:
    """The library's words by address, and its functions' (address, size) by name."""
    if library[:6] != b"\x7fELF\x02\x01":
        raise ValueError("not a 64-bit little-endian ELF file")
    segments_at, sections_at = struct.unpack_from("<QQ", library, 32)
    segment_size, segment_count, section_size, section_count = struct.unpack_from(
        "<4H", library, 54
    )
    segments = []
    for n in range(segment_count):
        kind, _, offset, address, _, size = struct.unpack_from(
            "<IIQQQQ", library, segments_at + n * segment_size
        )
        if kind == _LOAD:
            segments.append((address, address + size, offset))

    def word(address: int) -> int:
        for start, end, offset in segments:
            at = offset + address - start
            if start <= address and address + 4 <= end and at + 4 <= len(library):
                return int.from_bytes(library[at : at + 4], "little")
        raise ExtractError(f"address {address:#x} is outside the library")

    # Of each section: type, file offset, size, linked section.
    sections = [
        struct.unpack_from("<4xI16xQQI", library, sections_at + n * section_size)
        for n in range(section_count)
    ]
    functions = {}
    for kind, offset, size, link in sections:
        if kind != _DYNSYM or link >= len(sections):
            continue
        names = sections[link][1]
        for at in range(offset, offset + size, 24):
            name, address, length = struct.unpack_from("<I4xQQ", library, at)
            start = names + name
            text = library[start : library.find(b"\0", start)].decode("latin-1")
            functions[text] = (address, length)
    return word, functions


def _frames(word: Word, start: int, size: int) -> Frames:
    """The frame forms of one send function."""
    groups = _groups(word, start, size).values()
    forms = {
        name: next((ids for ids in groups if probe in ids), frozenset())
        for name, probe in PROBES.items()
    }
    causes = [f"{name}: command {PROBES[name]} is gone" for name, ids in forms.items() if not ids]
    for name, ids in forms.items():
        shared = sorted(other for other, probe in PROBES.items() if other != name and probe in ids)
        if shared:
            causes.append(f"{name}: one group with {', '.join(shared)}")
    if causes:
        raise ExtractError(*causes)
    text = forms["json_text"]
    caller: set[int] = set()
    for ids in _compared_together(word, start, size):
        together = ids & text - {PROBES["json_text"]}
        if len(together) > 1:
            caller |= together
    return Frames(forms, frozenset(caller))


def _differences(first: Frames, second: Frames) -> list[str]:
    """What the two send functions say differently, a line per command."""
    one, two = (
        {cmd: name for name, ids in frames.forms.items() for cmd in ids}
        for frames in (first, second)
    )
    out = [
        f"native library: command {cmd}: {one.get(cmd)} in one send function,"
        f" {two.get(cmd)} in the other"
        for cmd in sorted(one.keys() | two.keys())
        if one.get(cmd) != two.get(cmd)
    ]
    return out + [
        f"native library: command {cmd}: on the caller's channel in one send function only"
        for cmd in sorted(first.caller_channel ^ second.caller_channel)
    ]


def _signed(value: int, bits: int) -> int:
    return (value & ((1 << bits) - 1)) - ((value >> (bits - 1) & 1) << bits)


def _groups(word: Word, start: int, size: int) -> dict[int, frozenset[int]]:
    """Jump target -> command ids of the function's one switch (``word``: address -> u32)."""
    jumps = [pc for pc in range(start, start + size, 4) if word(pc) & 0xFFFFFC1F == 0xD61F0000]
    if len(jumps) != 1:
        raise ExtractError(f"{len(jumps)} jump tables, expected 1")
    first = last = page = table = anchor = None
    halves = scaled = False
    for pc in range(max(start, jumps[0] - 80), jumps[0], 4):
        i = word(pc)
        imm12 = i >> 10 & 0xFFF
        imm21 = _signed((i >> 5 & 0x7FFFF) << 2 | i >> 29 & 3, 21)
        if i & 0xFFC00000 == 0x51000000:  # sub w, w, #first id
            first = imm12
        elif i & 0xFFC0001F == 0x7100001F:  # cmp w, #ids - 1
            last = imm12
        elif i & 0x9F000000 == 0x90000000:  # adrp: the table's page
            page, table = (pc & ~0xFFF) + (imm21 << 12), None
        elif i & 0xFFC00000 == 0x91000000 and page is not None and table is None:
            table = page + imm12  # add: the table
        elif i & 0x9F000000 == 0x10000000:  # adr: what the entries count from
            anchor = pc + imm21
        elif i & 0xFFE00C00 == 0x78600800:  # ldrh: a 16-bit entry
            halves = True
        elif i & 0xFFE0FC00 == 0x8B000800:  # add x, x, x, lsl #2: the entry times 4
            scaled = True
    if not halves or not scaled:
        raise ExtractError("the switch has another shape")
    if first is None or last is None or table is None or anchor is None:
        raise ExtractError("the switch has another shape")
    groups: defaultdict[int, set[int]] = defaultdict(set)
    for n in range(last + 1):
        at = table + 2 * n
        entry = word(at & ~3) >> (at & 2) * 8 & 0xFFFF
        groups[anchor + 4 * entry].add(first + n)
    return {target: frozenset(ids) for target, ids in groups.items()}


def _compared_together(word: Word, start: int, size: int) -> list[set[int]]:
    """The ids the function compares (``cmp #id`` ... ``b.eq``) to one shared target."""
    by_target: defaultdict[int, set[int]] = defaultdict(set)
    pending: int | None = None
    for pc in range(start, start + size, 4):
        i = word(pc)
        if i & 0xFFC0001F == 0x7100001F:
            pending = i >> 10 & 0xFFF
        elif i & 0xFF000010 == 0x54000000:  # b.<cond>
            if pending is not None and i & 0xF == 0:
                by_target[pc + 4 * _signed(i >> 5, 19)].add(pending)
            pending = None
        elif i & 0x7C000000 == 0x14000000 or i & 0x3F000000 == 0x2B000000:
            pending = None  # another branch, or another instruction that sets the flags
    return [ids for ids in by_target.values() if len(ids) > 1]
