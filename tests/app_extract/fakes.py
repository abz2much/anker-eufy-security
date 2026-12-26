"""Made-up app files in the shapes the extractor reads. Nothing here comes from the app."""

from __future__ import annotations

import importlib
import json
import struct
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

apk: Any = importlib.import_module("app_extract.apk")

DATA = Path(__file__).resolve().parents[2] / "scripts" / "data"
APP_VERSION: str = json.loads((DATA / "app_version.json").read_text(encoding="utf-8"))[
    "app_version"
]
"""The app build every generator input comes from: the version the real facts need."""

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
    at: int,
    table: int,
    groups: Mapping[int, int],
    caller: tuple[int, ...],
    *,
    shape: bool,
    load: int,
    pad: int = 0,
) -> tuple[list[int], bytes]:
    """The instructions of one send function at ``at``, and its jump table. ``pad`` puts
    that many instructions between the first id and the rest of the switch: a decoy
    ``adrp``/``add`` pair, then nops."""
    first, last = min(groups), max(groups)
    p = 4 * pad
    anchor = at + 9 * 4 + p  # after the switch: one return per group, group 0 the default
    pages = (table >> 12) - ((at + 12 + p) >> 12)
    filler = [0x9000000C, 0x9100418C, *[_NOP] * (pad - 2)] if pad else []
    code = [
        0x51000000 | first << 10 | 1 << 5 | 8,  # sub w8, w1, #first
        *filler,  # adrp x12, +0; add x12, x12, #0x10; nops
        0x7100001F | (last - first) << 10 | 8 << 5,  # cmp w8, #count - 1
        0x54000008 | (anchor - (at + 8 + p)) // 4 << 5,  # b.hi default
        0x90000000 | (pages & 3) << 29 | pages >> 2 << 5 | 9,  # adrp x9, table
        0x91000000 | (table & 0xFFF) << 10 | 9 << 5 | 9,  # add x9, x9, table
        0x10000000 | (anchor - (at + 20 + p)) // 4 << 5 | 10,  # adr x10, anchor
        load | 9 << 5 | 11,  # ldrh w11, [x9, w8, uxtw #1]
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
    load: int = 0x78685800,
    pad: int = 0,
) -> bytes:
    """A small AArch64 library with two send functions that switch on the command id.

    ``groups`` gives each command a group number, ``second`` the second function's groups
    when they differ; both compare the ``caller`` ids to one target. ``shape=False``
    leaves out the jump, ``load`` is the instruction that reads a table entry, ``pad`` moves
    the first id further from the jump (see ``_function``).
    """
    image = bytearray(0x4000)
    strings = b"\0"
    symbols = bytes(24)
    for n, (name, own) in enumerate(zip(names, (groups, second or groups), strict=True)):
        at, table = _CODE + n * _STEP, _TABLE + n * _STEP
        code, jumps = _function(at, table, own, caller, shape=shape, load=load, pad=pad)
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


def _manifest(package: str, build: int, version: str | None, *, utf8: bool) -> bytes:
    """A binary AndroidManifest.xml whose one element has the package and the version."""
    ids = [0x0101021B, 0x0101021C]  # versionCode, versionName: named by resource id alone
    strings = ["", "", "package", "manifest", package, version or ""]
    texts = [
        bytes((len(s), len(s))) + s.encode() + b"\0"
        if utf8
        else struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
        for s in strings
    ]
    offsets = [sum(map(len, texts[:n])) for n in range(len(texts))]
    data = b"".join(texts)
    data += bytes(-len(data) % 4)
    start = 28 + 4 * len(strings)
    pool = struct.pack(
        "<HHIIIIII", 1, 28, start + len(data), len(strings), 0, 0x100 if utf8 else 0, start, 0
    )
    pool += struct.pack(f"<{len(strings)}I", *offsets) + data
    resources = struct.pack("<HHI2I", 0x0180, 8, 16, *ids)
    none = 0xFFFFFFFF
    attributes = [(none, 0, none, 8, 0, 0x10, build), (none, 2, 4, 8, 0, 3, 4)]
    if version is not None:
        attributes.append((none, 1, 5, 8, 0, 3, 5))
    element = struct.pack("<IIIIHHHHHH", 1, none, none, 3, 20, 20, len(attributes), 0, 0, 0)
    element += b"".join(struct.pack("<IIIHBBI", *a) for a in attributes)
    element = struct.pack("<HHI", 0x0102, 16, 8 + len(element)) + element
    body = pool + resources + element
    return struct.pack("<HHI", 3, 8, 8 + len(body)) + body


def fake_apks(
    folder: Path,
    *,
    builds: Mapping[str, int] | None = None,
    version: str = f"{APP_VERSION}_33274",
    package: str = apk.PACKAGE,
    files: Mapping[str, bytes] | None = None,
) -> Path:
    """Write ``base.apk`` and two splits to ``folder``: the first split holds the native
    library, the base the JSON files. ``builds`` gives single APKs another build number."""
    if files is None:
        files = dict.fromkeys(apk.FILES, b"{}") | {"native": fake_library(numbered(FORMS))}
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("base.apk", "split_a.apk", "split_b.apk"):
        build = (builds or {}).get(name, int(version.rpartition("_")[2]))
        named = version if name != "split_a.apk" else None
        with zipfile.ZipFile(folder / name, "w") as archive:
            archive.writestr(
                "AndroidManifest.xml",
                _manifest(package, build, named, utf8=name == "split_b.apk"),
            )
            for output, content in files.items():
                if name == ("split_a.apk" if output == "native" else "base.apk"):
                    archive.writestr(apk.FILES[output], content)
    return folder


FACTS_FILE = Path(__file__).resolve().parents[2] / "scripts" / "data" / "carried_facts.json"


def edited(folder: Path, *edits: tuple[str, str, Callable[[dict[str, Any]], object]]) -> Path:
    """A copy of the carried facts in ``folder``, each edit applied to one section's entry."""
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    for section, key, edit in edits:
        edit(facts[section][key])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "facts.json"
    path.write_text(json.dumps(facts), encoding="utf-8")
    return path


MODULE = "sec_setting_src_"


def fake_bundle(
    modules: Mapping[str, tuple[str, list[str | None]]] | None = None,
    *,
    settings: Mapping[str, str] | None = None,
    english: Mapping[str, str] | None = None,
    routes: tuple[str, list[str | None]] = ("", []),
    without: str | None = None,
) -> str:
    """Decompiled text of a settings bundle: the modules every bundle has, and ``modules``
    (name -> body, dependencies). ``routes`` is the navigation module."""

    cells = ", ".join(
        f"{key}: {json.dumps(ident)}"
        for key, ident in (settings or {"ledSwitch": "led_on_off"}).items()
    )
    found = {
        MODULE + "lib_logic_DeviceModelKeys.ts": (
            f"    arg5.DMKeys = undefined;\n    arg5.DMKeys = {{ {cells} }};",
            [],
        ),
        MODULE + "NavigationConfig.ts": routes,
        "sec_setting_resources_language_en.js": (
            "    const obj = { "
            + ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in (english or {}).items())
            + ' };\n    obj["One more"] = "One more text";\n    arg5.default = obj;',
            [],
        ),
        **(modules or {}),
    }
    return "function global() {\n" + "".join(
        f"  __d((arg0, arg1) => {{\n{body}\n  }}, {json.dumps(name)}, {json.dumps(deps)});\n"
        for name, (body, deps) in found.items()
        if name != without
    )


CHIME_TONES = MODULE + "notification_NotificationViewModel.ts"
CHIME_RANGE = MODULE + "indoorChime_viewModels_ChimeRingtoneSettingViewModel.ts"
CHIME_SCREEN = MODULE + "indoorChime_MiniBaseChimeSettingScreen.tsx"


def chime_modules(**bodies: str) -> dict[str, tuple[str, list[str | None]]]:
    """The chime screen's modules as the decompiler writes them: two tones, a lowest volume
    of 1 and one chime a doorbell leaves out. ``bodies`` (tones, range, screen) replace one."""
    tones = """
    exports.ringAlertTonesList = undefined;
    const items3 = [{ title: x.other, value: "5", soundName: "Not a tone" }, ];
    exports.alertTonesList = items3;
    const items4 = [{ title: x.default, value: "0", soundName: "Default" }, ];
    ({ title: x.default, value: "0", soundName: "Default" });
    items4[1] = { title: x.silent, value: "1", soundName: "Silent" };
    exports.ringAlertTonesList = items4;"""
    lowest = """
    exports.getChimeVolumeRange = undefined;
    const getChimeVolumeRange = (arg0) => {
      let num;
      const obj = { min: 1, max: num };
    };"""
    screen = """
      const memo = React.useMemo(() => {
        if (navigation(chimeDeviceList[5]).isT8215()) {
          let closure_0 = ["T8028"];
          const arr = chimeDeviceList || [];
          return arr.filter((item) => !item.some((item) => {
            const deviceSn = item.deviceSn;
            let startsWithResult;
            if (null != deviceSn) {
              startsWithResult = deviceSn.startsWith(item);
            }
            return startsWithResult;
          }));
        } else {
          return chimeDeviceList || [];
        }
      }, items);
      const model = navigation(chimeDeviceList[6]).useMiniBaseChimeSettingViewModel(memo);
      if (navigation(chimeDeviceList[5]).isT8215()) {
        open(chime);
      }"""
    return {
        CHIME_TONES: (bodies.get("tones", tones), []),
        CHIME_RANGE: (bodies.get("range", lowest), []),
        CHIME_SCREEN: (bodies.get("screen", screen), []),
    }
