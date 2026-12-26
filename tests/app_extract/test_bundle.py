"""The app's decompiled settings bundle, as named modules."""

from __future__ import annotations

import hashlib
import importlib
import io
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

from .fakes import fake_bundle

bundle: Any = importlib.import_module("app_extract.bundle")
ExtractError: Any = importlib.import_module("app_extract").ExtractError


def test_a_module_has_its_name_body_and_dependencies() -> None:
    found = bundle.parse(fake_bundle({"sec_setting_src_A.tsx": ("let a = 1;", ["b.js"])}))
    assert found["sec_setting_src_A.tsx"].deps == ("b.js",)
    assert "let a = 1;" in found["sec_setting_src_A.tsx"].body
    assert "led_on_off" not in found["sec_setting_src_A.tsx"].body


@pytest.mark.parametrize("missing", bundle.NEEDED)
def test_a_bundle_without_a_needed_module_is_refused(missing: str) -> None:
    with pytest.raises(ExtractError, match=re.escape(missing)):
        bundle.parse(fake_bundle(without=missing))


def test_a_module_that_ends_another_way_is_refused() -> None:
    text = fake_bundle({"sec_setting_src_A.tsx": ("", [])})
    with pytest.raises(ExtractError, match="1 of 4 modules"):
        bundle.parse(text.replace('}, "sec_setting_src_A.tsx", []);', "}, 7, []);"))


def test_the_settings_table_gives_identifiers() -> None:
    found = bundle.parse(fake_bundle(settings={"ledSwitch": "led_on_off", "b": "b"}))
    assert bundle.identifiers(found) == {"ledSwitch": "led_on_off", "b": "b"}


def test_a_settings_table_without_entries_is_refused() -> None:
    text = fake_bundle().replace('arg5.DMKeys = { ledSwitch: "led_on_off" }', "arg5.DMKeys = {  }")
    with pytest.raises(ExtractError, match="DMKeys"):
        bundle.identifiers(bundle.parse(text))


def test_the_english_texts_are_decoded() -> None:
    found = bundle.parse(fake_bundle(english={"wifi_key": "Wi\u2011Fi", "open": 'The "Open" one'}))
    assert bundle.english(found) == {"Wi\u2011Fi", 'The "Open" one', "One more text"}


def _app(folder: Path) -> Path:
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("index.android.hbc", b"made-up bytecode")
    folder.mkdir()
    with zipfile.ZipFile(folder / "split_feature_asset_pack.apk", "w") as archive:
        archive.writestr("assets/RN_ANDROID_SEC_SETTING.zip", inner.getvalue())
    return folder


def _program(path: Path, code: str) -> None:
    """An executable that runs ``code`` with this Python, whose path may hold a space."""
    path.with_suffix(".py").write_text(code, encoding="utf-8")
    path.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$0.py" "$@"\n', encoding="utf-8")
    path.chmod(0o755)


def _tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str) -> Path:
    """A stand-in for the decompiler whose hash is the expected one."""
    tool = tmp_path / "hermes-decomp"
    _program(tool, f"import pathlib, sys\n{body}\n")
    digest = hashlib.sha256(tool.read_bytes()).hexdigest()
    monkeypatch.setattr(bundle, "SHA256", {sys.platform: digest})
    return tool


def test_a_bundle_is_decompiled_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "text.js").write_text(fake_bundle(), encoding="utf-8")
    tool = _tool(
        tmp_path,
        monkeypatch,
        f"here = pathlib.Path({str(tmp_path)!r})\n"
        "assert pathlib.Path(sys.argv[2]).read_bytes() == b'made-up bytecode'\n"
        "with (here / 'runs').open('a') as log: log.write('x')\n"
        "pathlib.Path(sys.argv[4]).write_bytes((here / 'text.js').read_bytes())",
    )
    apks = _app(tmp_path / "apk")
    first = bundle.read(apks, tool, tmp_path / "work")
    assert bundle.read(apks, tool, tmp_path / "work") == first
    assert set(first) == set(bundle.NEEDED)
    assert (tmp_path / "runs").read_text() == "x"


def test_a_decompiler_that_fails_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(tmp_path, monkeypatch, "sys.exit('not a bundle')")
    with pytest.raises(ExtractError, match="not a bundle"):
        bundle.read(_app(tmp_path / "apk"), tool, tmp_path / "work")
    assert not list((tmp_path / "work").glob("*.js"))


def test_a_program_with_another_hash_is_not_run(tmp_path: Path) -> None:
    tool = tmp_path / "hermes-decomp"
    tool.write_bytes(b"other")
    with pytest.raises(ExtractError, match="SHA-256"):
        bundle.read(_app(tmp_path / "apk"), tool, tmp_path / "work")


def test_an_app_without_the_bundle_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(tmp_path, monkeypatch, "")
    with pytest.raises(ExtractError, match=r"split_feature_asset_pack\.apk"):
        bundle.read(tmp_path, tool, tmp_path / "work")


def test_the_checked_program_runs_not_one_of_that_name_on_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(tmp_path, monkeypatch, "sys.exit('the checked one')")
    other = tmp_path / "other" / tool.name
    other.parent.mkdir()
    _program(other, "import sys\nsys.exit('another one')\n")
    monkeypatch.setenv("PATH", str(other.parent))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ExtractError, match="the checked one"):
        bundle.read(_app(tmp_path / "apk"), Path(tool.name), tmp_path / "work")


def test_an_english_text_that_can_not_be_decoded_is_refused() -> None:
    text = fake_bundle(english={"a": "It is"}).replace("It is", r"It\x27s")
    with pytest.raises(ExtractError, match=re.escape(bundle.ENGLISH)):
        bundle.english(bundle.parse(text))
