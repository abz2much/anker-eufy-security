"""One build of the eufy Android app: its version and the files the extractor needs.

Everything is read in memory; nothing from an APK is written to disk here.
"""

from __future__ import annotations

import json
import struct
import zipfile
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app_extract import ExtractError

PACKAGE = "com.oceanwing.battery.cam"
FILES = {
    "native": "lib/arm64-v8a/libmega_media_sdk.so",
    "hb_capability_config.json": "assets/json/hb_capability_config.json",
    "device_configuration.json": "assets/json/device_configuration.json",
    "time_zone_local.json": "res/raw/time_zone_local.json",
}
"""Output name -> path in the APKs."""

_VERSION_CODE, _VERSION_NAME = 0x0101021B, 0x0101021C  # Android's attribute resource ids
_STRINGS, _RESOURCES, _ELEMENT = 0x0001, 0x0180, 0x0102  # binary XML chunk types
_UTF8 = 0x100  # string pool flag
_STRING = 3  # attribute value type
_UNREADABLE = (
    OSError, EOFError, zipfile.BadZipFile, zlib.error, struct.error, LookupError, ValueError,
    RuntimeError, OverflowError,
)  # fmt: skip


@dataclass(frozen=True)
class App:
    """One app build: ``version`` as ``6.1.40``, and the needed files by output name."""

    version: str
    build: int
    files: Mapping[str, bytes]


def read(folder: Path, version: str) -> App:
    """The build in ``folder`` (its base and split APKs), which must be ``version``."""
    causes: list[str] = []
    manifests: dict[str, dict[int | str, int | str]] = {}
    files: dict[str, bytes] = {}
    paths = sorted(folder.glob("*.apk"))
    if folder / "base.apk" not in paths:
        raise ExtractError(f"base.apk: not found in {folder}")
    for path in paths:
        try:
            with zipfile.ZipFile(path) as archive:
                manifests[path.name] = _manifest(archive.read("AndroidManifest.xml"))
                members = set(archive.namelist())
                for name, member in FILES.items():
                    if member in members and name not in files:
                        files[name] = archive.read(member)
        except _UNREADABLE as err:
            causes.append(f"{path.name}: not readable ({err})")
    builds = {name: m.get(_VERSION_CODE) for name, m in manifests.items()}
    causes += [
        f"{name}: package {m.get('package')}, expected {PACKAGE}"
        for name, m in manifests.items()
        if m.get("package") != PACKAGE
    ]
    if len(set(builds.values())) > 1:
        found = ", ".join(f"{name} {build}" for name, build in builds.items())
        causes.append(f"APKs of different builds: {found}")
    base = manifests.get("base.apk", {})
    if base:
        named = str(base.get(_VERSION_NAME)).partition("_")[0]
        if named != version:
            causes.append(f"base.apk: app version {named}, expected {version}")
    causes += [f"{member}: in no APK" for name, member in FILES.items() if name not in files]
    for name, content in files.items():
        if name.endswith(".json"):
            try:
                json.loads(content)
            except ValueError as err:
                causes.append(f"{FILES[name]}: no JSON ({err})")
    build = base.get(_VERSION_CODE)
    if base and not isinstance(build, int):
        causes.append("base.apk: no build number")
    if causes or not isinstance(build, int):
        raise ExtractError(*causes)
    return App(version, build, files)


def _manifest(data: bytes) -> dict[int | str, int | str]:
    """The attributes of a binary manifest's first element, by resource id, else by name."""
    strings: list[str] = []
    ids: tuple[int, ...] = ()
    at = 8  # after the file's own chunk header
    while at < len(data):
        kind, header, size = struct.unpack_from("<HHI", data, at)
        if size < 8:
            raise ValueError("malformed manifest")
        if kind == _STRINGS:
            strings = _strings(data, at, header)
        elif kind == _RESOURCES:
            ids = struct.unpack_from(f"<{(size - header) // 4}I", data, at + header)
        elif kind == _ELEMENT:
            start, width, count = struct.unpack_from("<HHH", data, at + 24)
            out: dict[int | str, int | str] = {}
            for n in range(count):
                name, value_type, value = struct.unpack_from(
                    "<4xI7xBI", data, at + 16 + start + n * width
                )
                key = ids[name] if name < len(ids) else strings[name]
                out[key] = strings[value] if value_type == _STRING else value
            return out
        at += size
    raise ValueError("manifest without an element")


def _strings(data: bytes, at: int, header: int) -> list[str]:
    """The string pool at ``at``."""
    count, _, flags, start = struct.unpack_from("<4I", data, at + 8)
    out = []
    for offset in struct.unpack_from(f"<{count}I", data, at + header):
        pos = at + start + offset
        if flags & _UTF8:  # two lengths (characters, bytes) of one or two bytes each
            pos += 2 if data[pos] & 0x80 else 1
            length = data[pos]
            pos += 1
            if length & 0x80:
                length = (length & 0x7F) << 8 | data[pos]
                pos += 1
            out.append(data[pos : pos + length].decode("utf-8"))
        else:
            length = int.from_bytes(data[pos : pos + 2], "little")
            pos += 2
            if length & 0x8000:
                length = (length & 0x7FFF) << 16 | int.from_bytes(data[pos : pos + 2], "little")
                pos += 2
            out.append(data[pos : pos + 2 * length].decode("utf-16-le"))
    return out
