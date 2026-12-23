"""The comparison of regenerated model files with the shipped ones."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pytest

compare_models: Any = importlib.import_module("compare_models")


def _model(**settings: Any) -> dict[str, Any]:
    source = {"app_version": "6.1.40", "handler": "a", "handler_date": "d", "td_version": "1"}
    return {"product_code": "T8170", "source": source, "settings": settings}


def test_each_difference_is_one_line() -> None:
    old = _model(led_on_off={"kind": "bool", "page": "SettingsGeneral"}, gone={"kind": "bool"})
    new = _model(led_on_off={"kind": "bool", "unit": "s"}, added={"kind": "enum"})
    assert compare_models.compare(old, new) == [
        "T8170 added: only in the new file",
        "T8170 gone: only in the old file",
        'T8170 led_on_off.page: "SettingsGeneral" -> none',
        'T8170 led_on_off.unit: none -> "s"',
    ]


def test_the_same_model_has_no_difference() -> None:
    assert compare_models.compare(_model(a={"kind": "bool"}), _model(a={"kind": "bool"})) == []


def test_a_new_description_or_handler_is_a_change_at_eufy() -> None:
    new = _model()
    new["source"] |= {"td_version": "2", "handler": "b", "app_version": "7"}
    assert compare_models.compare(_model(), new) == [
        'T8170 source.app_version: "6.1.40" -> "7"',
        'T8170 source.handler: "a" -> "b" (changed at eufy)',
        'T8170 source.td_version: "1" -> "2" (changed at eufy)',
    ]


def test_a_difference_outside_the_settings_is_listed() -> None:
    assert compare_models.compare(_model(), _model() | {"battery": 1}) == [
        "T8170 battery: none -> 1"
    ]


def test_the_command_compares_every_new_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, model in (("old", _model(a={"unit": "s"})), ("new", _model(a={}))):
        (tmp_path / name).mkdir()
        (tmp_path / name / "T8170.json").write_text(json.dumps(model), encoding="utf-8")
    (tmp_path / "new" / "INDEX.json").write_text("{}", encoding="utf-8")
    args = [str(tmp_path / "new"), "--old", str(tmp_path / "old")]
    assert compare_models.main(args) == 1
    assert capsys.readouterr().out == 'T8170 a.unit: "s" -> none\n1 difference in 1 model\n'
    assert compare_models.main([str(tmp_path / "old"), "--old", str(tmp_path / "old")]) == 0


def test_a_folder_without_model_files_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "INDEX.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as err:
        compare_models.main([str(tmp_path)])
    assert err.value.code == 2
