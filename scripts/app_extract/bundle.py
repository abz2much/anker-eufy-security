"""The app's React Native settings bundle, as text modules under their source file names.

hermes-decomp (a separate program, checked by its SHA-256) turns the bytecode into
JavaScript text, which is only read, never run.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app_extract import ExtractError

_DATA = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "hermes_decomp.json").read_text("utf-8")
)
SHA256: Mapping[str, str] = _DATA["sha256"]
"""The decompiler's hash per ``sys.platform``."""

SETTINGS = "sec_setting_src_lib_logic_DeviceModelKeys.ts"
ROUTES = "sec_setting_src_NavigationConfig.ts"
ENGLISH = "sec_setting_resources_language_en.js"
NEEDED = (SETTINGS, ROUTES, ENGLISH)

_APK, _ZIP, _BYTECODE = (
    "split_feature_asset_pack.apk",
    "assets/RN_ANDROID_SEC_SETTING.zip",
    "index.android.hbc",
)
_MODULE = re.compile(r'^  __d\((.*?)^  \}, "([^"\n]+)", (\[[^\n]*\])\);$', re.MULTILINE | re.DOTALL)
_TEXT = r'"((?:[^"\\\n]|\\.)*)"'


@dataclass(frozen=True)
class Module:
    """One source file of the bundle: its decompiled text, and the modules it requires in
    the order of its ``dependencyMap`` (None for one without a name)."""

    name: str
    body: str
    deps: tuple[str | None, ...]


def read(apks: Path, tool: Path, work: Path) -> dict[str, Module]:
    """The modules of the settings bundle in ``apks``. The decompiled text is kept in
    ``work``, so the same bundle and program decompile once."""
    tool = tool.resolve()  # a bare name would run the PATH's program, not the checked one
    try:
        program = hashlib.sha256(tool.read_bytes()).hexdigest()
    except OSError as err:
        raise ExtractError(f"hermes-decomp: not readable ({err})") from err
    if program != SHA256.get(sys.platform):
        raise ExtractError(f"{tool}: not hermes-decomp {_DATA['version']} (SHA-256 {program})")
    try:
        with zipfile.ZipFile(apks / _APK) as apk:
            packed = io.BytesIO(apk.read(_ZIP))
        with zipfile.ZipFile(packed) as inner:
            bytecode = inner.read(_BYTECODE)
    except (OSError, KeyError, zipfile.BadZipFile) as err:
        raise ExtractError(f"{_APK}: no settings bundle ({err})") from err
    text = work / f"{hashlib.sha256(bytecode).hexdigest()[:16]}-{program[:16]}.js"
    if not text.is_file():
        _decompile(tool, bytecode, text)
    return parse(text.read_text("utf-8"))


def _decompile(tool: Path, bytecode: bytes, text: Path) -> None:
    text.parent.mkdir(parents=True, exist_ok=True)
    source, out = text.with_suffix(".hbc"), text.with_suffix(".tmp")
    try:
        source.write_bytes(bytecode)
        subprocess.run(
            [tool, "decompile", source, "-o", out], check=True, capture_output=True, timeout=600
        )
        out.replace(text)
    except (OSError, subprocess.SubprocessError) as err:
        said = getattr(err, "stderr", None) or b""
        raise ExtractError(
            f"hermes-decomp: {said.decode(errors='replace').strip() or err}"
        ) from err
    finally:
        source.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def parse(text: str) -> dict[str, Module]:
    """The modules of a decompiled bundle, by source file name."""
    found = {
        name: Module(name, body, tuple(json.loads(deps)))
        for body, name, deps in _MODULE.findall(text)
    }
    started = len(re.findall(r"^  __d\(", text, re.MULTILINE))
    causes = [f"settings bundle: no module {name}" for name in NEEDED if name not in found]
    if started != len(found):
        causes.append(f"settings bundle: {started - len(found)} of {started} modules not read")
    if causes:
        raise ExtractError(*causes)
    return found


def identifiers(modules: Mapping[str, Module]) -> dict[str, str]:
    """The app's table of settings: the name its code uses -> the setting's identifier."""
    rows = re.search(r"\.DMKeys = \{([^\n]*)\};", modules[SETTINGS].body)
    found = dict(re.findall(rf'"?(\w+)"?: {_TEXT}', rows[1])) if rows else {}
    if not found:
        raise ExtractError(f"settings bundle: no DMKeys in {SETTINGS}")
    return found


def english(modules: Mapping[str, Module]) -> frozenset[str]:
    """Every text of the app's English language table."""
    try:
        return frozenset(
            json.loads(f'"{text}"') for text in re.findall(rf"[:=] {_TEXT}", modules[ENGLISH].body)
        )
    except ValueError as err:
        raise ExtractError(f"settings bundle: a text of {ENGLISH} is not readable ({err})") from err
