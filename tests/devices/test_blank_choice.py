"""A blank choice in eufy's own data (an enum value ``""``) is no option, and an empty
report reads as the setting's default: the S340 (T8170)'s own data reads its empty
snooze report so (Off), the doorbells' data lacks that read."""

from __future__ import annotations

import base64

import pytest

from anker_eufy_security.devices import model_settings as ms
from anker_eufy_security.devices.recipes import ConnectType

BLANK: list[tuple[str, str, object]] = [
    *((code, "device_snooze_time", -1) for code in ("T8200", "T8213", "T8214", "T8214C")),
    ("T6310", "view_mode", 1),
    ("T8419", "watermark_set", 2),
    ("T8W11", "watermark_set", 2),
]


@pytest.mark.parametrize(("code", "key", "default"), BLANK)
def test_a_blank_choice_is_no_option_and_an_empty_report_reads_as_the_default(
    code: str, key: str, default: object
) -> None:
    for context in (None, ConnectType.HB3):
        setting = ms.settings_of(code, context)[key]
        assert "" not in setting.values
        assert "" not in (setting.labels or {})
        # Readable (the doorbells' snooze): an empty report is the default. Unreadable
        # (view mode, watermark there): nothing to read.
        assert setting.decode("") == (default if setting.readable else None)
        with pytest.raises(ValueError, match="is not one of"):
            setting.validate("")


def test_the_doorbell_snooze_still_reads_and_writes_its_real_values() -> None:
    snooze = ms.settings_of("T8214", ConnectType.HB3)["device_snooze_time"]
    report = base64.b64encode(b'{"snooze_time":3600}').decode()
    assert snooze.decode(report) == 1
    assert snooze.values == (-1, 0, 1, 2, 3, 4)


def test_no_bundled_enum_offers_a_blank_choice() -> None:
    blank = [
        (code, s.key)
        for code in ms.bundled_codes()
        for s in ms.settings_of(code).values()
        if s.kind is ms.SettingKind.ENUM and "" in s.values
    ]
    assert blank == []
