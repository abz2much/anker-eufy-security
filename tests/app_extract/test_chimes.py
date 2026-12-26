"""The chime screen's rules: read from the settings bundle, with the carried ranges."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from anker_eufy_security.devices import _chime_data

from .fakes import (
    APP_VERSION,
    CHIME_RANGE,
    CHIME_SCREEN,
    CHIME_TONES,
    FACTS_FILE,
    chime_modules,
    fake_bundle,
)

bundle: Any = importlib.import_module("app_extract.bundle")
carried: Any = importlib.import_module("app_extract.carried")
chimes: Any = importlib.import_module("app_extract.chimes")
gen_chimes: Any = importlib.import_module("gen_chimes")
ExtractError: Any = importlib.import_module("app_extract").ExtractError

RANGES = {"T8028": {"volume_max": 100, "repeater": True}}


def _read(*, without: str | None = None, **bodies: str) -> Any:
    return chimes.read(bundle.parse(fake_bundle(chime_modules(**bodies), without=without)))


def test_the_tones_the_lowest_volume_and_the_exclusions_are_read() -> None:
    assert _read() == {
        "tones": [{"value": "0", "label": "Default"}, {"value": "1", "label": "Silent"}],
        "volume_min": 1,
        "excluded": {"T8215": ["T8028"]},
    }


@pytest.mark.parametrize("missing", [CHIME_TONES, CHIME_RANGE, CHIME_SCREEN])
def test_a_missing_module_is_named(missing: str) -> None:
    with pytest.raises(ExtractError, match=missing):
        _read(without=missing)


_FIRST = '    const a = [{ title: x, value: "0", soundName: "Default" }, , ];\n'
_LAST = "    exports.ringAlertTonesList = a;"


@pytest.mark.parametrize(
    ("bodies", "module"),
    [
        ({"tones": ""}, CHIME_TONES),
        ({"tones": "    const a = [];\n" + _LAST}, CHIME_TONES),
        ({"tones": '    a[1] = { value: "1", soundName: "Silent" };\n' + _LAST}, CHIME_TONES),
        # three places, of which one is not filled
        ({"tones": _FIRST + '    a[2] = { value: "2", soundName: "B" };\n' + _LAST}, CHIME_TONES),
        # a tone held in a variable, which this rule does not follow
        (
            {
                "tones": _FIRST
                + '    a[1] = { value: "1", soundName: "B" };\n    a[2] = b;\n'
                + _LAST
            },
            CHIME_TONES,
        ),
        ({"range": "const obj = { min: 1, max: num };"}, CHIME_RANGE),
        ({"screen": "let closure_0 = [];"}, CHIME_SCREEN),
    ],
)
def test_a_rule_of_another_shape_is_refused(bodies: dict[str, str], module: str) -> None:
    with pytest.raises(ExtractError, match=module):
        _read(**bodies)


_BRANCH = "if (navigation(chimeDeviceList[5]).isT8215()) {\n          let"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('["T8028"]', "[]"),
        ('["T8028"]', '["T8028", other]'),
        ('["T8028"]', '[{"a": 1}]'),
        ('["T8028"]', '["T80"]'),
        (".isT8215()) {\n          let", ".isT8215() || x.isT8216()) {\n          let"),
        (_BRANCH, _BRANCH.replace("if (", "if (x.isT8216() || ")),
        ("        } else {\n", '        } else if (x.isT8216()) {\n          let b = ["T8023"];\n'),
        ("        } else {\n", "        } else if (x.isT8216()) {\n          return other;\n"),
        ("startsWithResult = deviceSn.startsWith(item);", "startsWithResult = other(item);"),
        ("useMiniBaseChimeSettingViewModel(memo)", "useMiniBaseChimeSettingViewModel(memo2)"),
    ],
)
def test_an_exclusion_that_is_not_wholly_read_is_refused(old: str, new: str) -> None:
    screen = chime_modules()[CHIME_SCREEN][0]
    assert screen.count(old) == 1
    with pytest.raises(ExtractError, match=CHIME_SCREEN):
        _read(screen=screen.replace(old, new))


_EXPORT = "    exports.ringAlertTonesList = items4;"
_PUSH = '    items4.push({ title: x, value: "2", soundName: "Third" });'


@pytest.mark.parametrize(
    "lines",
    [
        f"{_PUSH}\n{_EXPORT}",
        f"{_EXPORT}\n{_PUSH}",
        f'{_EXPORT}\n    items4[2] = {{ title: x, value: "2", soundName: "Third" }};',
        f"{_EXPORT}\n    exports.ringAlertTonesList.push(third);",
        f"{_EXPORT}\n    exports.ringAlertTonesList = items5;",
        f'    items4[1] = {{ title: x, value: "2", soundName: "Third" }};\n{_EXPORT}',
    ],
)
def test_a_tone_list_changed_in_another_way_is_refused(lines: str) -> None:
    tones = chime_modules()[CHIME_TONES][0]
    assert tones.count(_EXPORT) == 1
    with pytest.raises(ExtractError, match=CHIME_TONES):
        _read(tones=tones.replace(_EXPORT, lines))


def test_every_unreadable_rule_is_listed() -> None:
    with pytest.raises(ExtractError) as err:
        _read(tones="", screen="")
    assert len(err.value.causes) == 2


def test_the_generator_takes_the_rules() -> None:
    doc = chimes.rules_doc(_read(), RANGES, APP_VERSION)
    assert gen_chimes.rules(doc) == {
        "tones": [[0, "Default"], [1, "Silent"]],
        "volume_min": 1,
        "chimes": RANGES,
        "excluded": {"T8215": ["T8028"]},
    }


def test_an_excluded_chime_without_a_range_is_refused() -> None:
    with pytest.raises(ExtractError, match="T8028"):
        chimes.rules_doc(_read(), {}, APP_VERSION)


def test_the_carried_ranges_are_the_shipped_ones() -> None:
    assert carried.load(FACTS_FILE, APP_VERSION).chimes == _chime_data.CHIMES
