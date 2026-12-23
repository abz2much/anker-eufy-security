"""Read maps built from the eufy app's write echo, not the form the device stores: a live
E340 (T8214) behind a HomeBase 3 stores its package switches as "1"/"0" (the maps know
"true"/"false"), and its delivery guard with a top-level "transaction" member after any
change in the app (the map knows the object without it)."""

from __future__ import annotations

import pytest

from anker_eufy_security.devices import model_settings as ms
from anker_eufy_security.devices.recipes import ConnectType

CONTEXTS: list[dict[str, object]] = [
    {"connect": ConnectType.HB3},
    {"connect": None, "standalone": True},
]


@pytest.mark.parametrize("where", CONTEXTS)
@pytest.mark.parametrize(
    "key", ["device_packages_guard_switch", "device_packages_uncollected_alert_swich"]
)
def test_a_package_switch_reads_the_one_and_zero_the_device_stores(
    where: dict[str, object], key: str
) -> None:
    switch = ms.settings_of("T8214", **where)[key]  # type: ignore[arg-type]
    assert switch.decode("1") is True
    assert switch.decode("0") is False
    assert switch.decode("") is False
    assert switch.decode("true") is True
    assert switch.decode("false") is False


@pytest.mark.parametrize("where", CONTEXTS)
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"ai_bottom_switch":0,"ai_front_switch":0,"transaction":"1700000000001"}', False),
        ('{"ai_bottom_switch":1024,"ai_front_switch":0,"transaction":"1700000000002"}', True),
        ('{"ai_bottom_switch":0,"ai_front_switch":0}', False),
        ('{"ai_bottom_switch":1024,"ai_front_switch":0}', True),
        (
            '{ "ai_front_switch": 0, "transaction": "1700000000003", "ai_bottom_switch": 1024 }',
            True,
        ),
        ('{"ai_bottom_switch":1024,"ai_front_switch":5,"transaction":"1700000000004"}', None),
        ('{"ai_bottom_switch":1024,"ai_front_switch":5}', None),
        ('{"ai_bottom_switch":1024}', None),
        ("1", None),
        ('["ai_bottom_switch"]', None),
    ],
)
def test_the_delivery_guard_reads_its_object_whatever_the_transaction_spacing_or_order(
    where: dict[str, object], raw: str, expected: bool | None
) -> None:
    guard = ms.settings_of("T8214", **where)["device_delivered_guard_switch"]  # type: ignore[arg-type]
    assert guard.decode(raw) is expected


def test_the_t8215_delivery_guard_reads_its_front_switch_with_a_transaction() -> None:
    guard = ms.settings_of("T8215", ConnectType.HB3)["device_delivered_guard_switch"]
    on = '{"ai_bottom_switch":0,"ai_front_switch":1024,"transaction":"1700000000005"}'
    off = '{"ai_bottom_switch":0,"ai_front_switch":0,"transaction":"1700000000006"}'
    assert guard.decode(on) is True
    assert guard.decode(off) is False


def test_a_map_of_other_values_is_left_as_it_is() -> None:
    """The doorbell's power mode map (an enum, keys no "true"/"false" or object) reads
    as its bundled data has it."""
    mode = ms.settings_of("T8214", ConnectType.HB3)["power_manager_mode"]
    bundled = ms._bundled_file("T8214")["settings"]["power_manager_mode"]["read"]["map"]
    assert mode._read_map == bundled
    assert mode.decode("true") is None


def test_only_the_delivery_guard_drops_a_transaction_member() -> None:
    """Only the delivery guard was seen storing a transaction: another object map (the
    doorbell's familiar faces switch) still reads its exact stored text only."""
    faces = ms.settings_of("T8214", ConnectType.HB3)["device_familiar_faces_detection_switch"]
    assert faces.decode('{"ai_bottom_switch":0,"ai_front_switch":4}') is True
    assert (
        faces.decode('{"ai_bottom_switch":0,"ai_front_switch":4,"transaction":"1700000000007"}')
        is None
    )
