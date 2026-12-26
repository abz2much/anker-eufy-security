"""One build of the app, read from its APKs."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest

from .fakes import APP_VERSION, fake_apks

apk: Any = importlib.import_module("app_extract.apk")
ExtractError: Any = importlib.import_module("app_extract").ExtractError


def test_a_build_gives_its_version_and_files(tmp_path: Path) -> None:
    app = apk.read(fake_apks(tmp_path), APP_VERSION)
    assert (app.version, app.build) == (APP_VERSION, 33274)
    assert set(app.files) == set(apk.FILES)


@pytest.mark.parametrize(
    ("kwargs", "causes"),
    [
        ({"builds": {"split_a.apk": 33100}}, ["33100", "33274"]),
        ({"builds": {"split_b.apk": 33100}}, ["33100", "33274"]),
        ({"version": "6.2.0_34000"}, ["6.2.0", APP_VERSION]),
        ({"package": "com.example.other"}, ["com.example.other"]),
        ({"files": {}}, list(apk.FILES.values())),
        ({"files": dict.fromkeys(apk.FILES, b"{")}, ["hb_capability_config.json"]),
    ],
)
def test_a_wrong_build_is_refused(tmp_path: Path, kwargs: Any, causes: list[str]) -> None:
    with pytest.raises(ExtractError) as err:
        apk.read(fake_apks(tmp_path, **kwargs), APP_VERSION)
    assert all(cause in str(err.value) for cause in causes)


def test_a_folder_without_a_readable_base_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ExtractError, match=r"base\.apk"):
        apk.read(tmp_path, APP_VERSION)
    (tmp_path / "base.apk").write_bytes(b"cut short")
    with pytest.raises(ExtractError, match=r"base\.apk"):
        apk.read(tmp_path, APP_VERSION)


def test_an_apk_packed_in_an_unknown_way_is_refused(tmp_path: Path) -> None:
    path = fake_apks(tmp_path) / "split_a.apk"
    data = bytearray(path.read_bytes())
    data[data.index(b"PK\x01\x02") + 10] = 99  # the first member's compression method
    path.write_bytes(data)
    with pytest.raises(ExtractError, match=r"split_a\.apk: not readable"):
        apk.read(tmp_path, APP_VERSION)
