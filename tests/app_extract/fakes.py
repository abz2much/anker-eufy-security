"""Made-up app files in the shapes the extractor reads. Nothing here comes from the app."""

from __future__ import annotations

import struct
from collections.abc import Mapping

SENDERS = (
    "_ZN16P2PSessionSender21sendP2PSessionCommandEPciiPvS1_S1_",
    "_ZN10RTCChannel21sendRTCSessionCommandEPKciiPvS2_S2_",
)
FORMS = {
    "ecb_channel_value": {1400, 1403},
    "ecb_station": {1224},
    "ecb_value": {1249, 1250},
    "channel_value": {1013},
    "json_text": {1204, 1271, 1350},
    "string_int": {1215},
    "wrap_1700": {1700},
}
"""Frame form -> made-up command ids, each with the command the extractor knows it by."""

_NOP, _RET = 0xD503201F, 0xD65F03C0
_CODE, _TABLE = 0x1000, 0x3000  # first function, first jump table
_STEP = 0x800  # from one function (or table) to the next


def numbered(forms: Mapping[str, set[int]]) -> dict[int, int]:
    """Command -> group number, one group per form."""
    return {cmd: n for n, cmds in enumerate(forms.values(), 1) for cmd in cmds}


def _function(
    at: int, table: int, groups: Mapping[int, int], caller: tuple[int, ...], *, shape: bool
) -> tuple[list[int], bytes]:
    """The instructions of one send function at ``at``, and its jump table."""
    first, last = min(groups), max(groups)
    anchor = at + 9 * 4  # after the switch: one return per group, group 0 the default
    pages = (table >> 12) - ((at + 12) >> 12)
    code = [
        0x51000000 | first << 10 | 1 << 5 | 8,  # sub w8, w1, #first
        0x7100001F | (last - first) << 10 | 8 << 5,  # cmp w8, #count - 1
        0x54000008 | (anchor - (at + 8)) // 4 << 5,  # b.hi default
        0x90000000 | (pages & 3) << 29 | pages >> 2 << 5 | 9,  # adrp x9, table
        0x91000000 | (table & 0xFFF) << 10 | 9 << 5 | 9,  # add x9, x9, table
        0x10000000 | (anchor - (at + 20)) // 4 << 5 | 10,  # adr x10, anchor
        0x78685800 | 9 << 5 | 11,  # ldrh w11, [x9, w8, uxtw #1]
        0x8B0B0800 | 10 << 5 | 10,  # add x10, x10, x11, lsl #2
        0xD61F0000 | 10 << 5 if shape else _NOP,  # br x10
    ]
    code += [_RET] * (max(groups.values()) + 1)
    shared = len(code) + 3 * len(caller)
    for cmd in caller:
        code += [0x7100001F | cmd << 10 | 1 << 5, 0xAA0003E3]  # cmp w1, #cmd; mov x3, x0
        code.append(0x54000000 | (shared - len(code)) << 5)  # b.eq shared
    code.append(_RET)
    entries = [groups.get(cmd, 0) for cmd in range(first, last + 1)]
    return code, struct.pack(f"<{len(entries)}H", *entries)


def fake_library(
    groups: Mapping[int, int],
    *,
    second: Mapping[int, int] | None = None,
    caller: tuple[int, ...] = (1204, 1271),
    names: tuple[str, str] = SENDERS,
    shape: bool = True,
) -> bytes:
    """A small AArch64 library with two send functions that switch on the command id.

    ``groups`` gives each command a group number, ``second`` the second function's groups
    when they differ; both compare the ``caller`` ids to one target. ``shape=False``
    leaves out the jump.
    """
    image = bytearray(0x4000)
    strings = b"\0"
    symbols = bytes(24)
    for n, (name, own) in enumerate(zip(names, (groups, second or groups), strict=True)):
        at, table = _CODE + n * _STEP, _TABLE + n * _STEP
        code, jumps = _function(at, table, own, caller, shape=shape)
        struct.pack_into(f"<{len(code)}I", image, at, *code)
        image[table : table + len(jumps)] = jumps
        symbols += struct.pack("<IBBHQQ", len(strings), 0x12, 0, 1, at, 4 * len(code))
        strings += name.encode() + b"\0"
    symbols_at, strings_at, sections_at = 0x200, 0x300, 0x400
    image[symbols_at : symbols_at + len(symbols)] = symbols
    image[strings_at : strings_at + len(strings)] = strings
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = (3, 183, 1, 0, 64, sections_at, 0, 64, 56, 1, 64, 3, 0)
    struct.pack_into("<16sHHIQQQIHHHHHH", image, 0, ident, *header)
    struct.pack_into("<IIQQQQQQ", image, 64, 1, 5, 0, 0, 0, len(image), len(image), 0x1000)
    for n, (kind, offset, size, link, entry) in enumerate(
        ((11, symbols_at, len(symbols), 2, 24), (3, strings_at, len(strings), 0, 0)), 1
    ):
        struct.pack_into(
            "<IIQQQQIIQQ", image, sections_at + 64 * n, 0, kind, 0, offset, offset, size, link,
            0, 8, entry,
        )  # fmt: skip
    return bytes(image)
