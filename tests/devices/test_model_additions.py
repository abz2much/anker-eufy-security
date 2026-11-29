"""Settings the library adds where a device reports a value its bundled data does not list."""

from __future__ import annotations

from anker_eufy_security.devices import model_settings as ms
from anker_eufy_security.devices.model_settings import SettingMeaning
from anker_eufy_security.devices.recipes import ConnectType


def test_an_entry_sensor_t8900_reads_its_tamper_state_as_the_newer_sensors_do() -> None:
    """A T8900 reports 61015 (seen on one behind a HomeBase 3) though its thing description
    (version 60) lists no tamper; it reads as the T90E0's sensor_disassemble_status."""
    for context in (None, ConnectType.HB3):
        tamper = ms.settings_of("T8900", context)["sensor_disassemble_status"]
        reference = ms.settings_of("T90E0", context)["sensor_disassemble_status"]
        assert tamper.meaning is SettingMeaning.TAMPER
        assert tamper.read_param == 61015
        assert not tamper.writable
        assert (tamper.kind, tamper.section, tamper.role, tamper.shown) == (
            reference.kind,
            reference.section,
            reference.role,
            reference.shown,
        )
        assert tamper.decode("1") is True
        assert tamper.decode("0") is False


def test_an_addition_never_replaces_a_bundled_setting() -> None:
    """Every addition is for a key the model's bundled data lacks."""
    for code, added in ms.LIBRARY_ADDITIONS.items():
        bundled = ms._bundled_entries(code)
        assert not set(added) & set(bundled), code


def test_a_motion_sensor_t8910_reads_whether_it_is_in_test_mode() -> None:
    """A T8910 reports its work mode on 1612: 1 in the app's test mode (the only mode in
    which it sends detections over P2P), 0 out of it (eufy-sdk, verified on a T8910)."""
    for context in (None, ConnectType.HB3):
        mode = ms.settings_of("T8910", context)["sensor_test_mode"]
        assert mode.read_param == 1612
        assert not mode.writable
        # On the sensor's settings page in the app, not its card: a running test.
        assert mode.shown is ms.SettingShown.PAGE
        assert mode.meaning is ms.SettingMeaning.TESTING
        assert mode.decode("1") is True
        assert mode.decode("0") is False


def test_an_e340_behind_a_homebase_3_reads_its_volumes_where_it_reports_them() -> None:
    """Behind a HomeBase 3 an E340 reports its speaker volume on 1230 and its ring
    volume on 1708, not on the 2003 and 2022 its own data reads (a live E340's
    parameter list; bropat reads a battery doorbell's so; the old integration reads 80
    from 1230 on the same doorbell). Standalone stays as the data reads it."""
    hb3 = ms.settings_of("T8214", ConnectType.HB3)
    assert hb3["speaker_volume"].read_param == 1230
    assert hb3["device_audio_ringtone_volume"].read_param == 1708
    assert hb3["speaker_volume"].decode("80") == 80
    alone = ms.settings_of("T8214", standalone=True)
    assert alone["speaker_volume"].read_param == 2003
    assert alone["device_audio_ringtone_volume"].read_param == 2022


def test_an_e340_ring_volume_write_behind_a_homebase_3_updates_the_value_it_reads() -> None:
    ring = ms.settings_of("T8214", ConnectType.HB3)["device_audio_ringtone_volume"]
    ctx = ms.WriteContext(
        standalone=False, channel=0, device_sn="T8214P0000000001", station_sn="T8030P0000000001"
    )
    wire = ring.encode(40, ctx)
    assert wire.cmd == 1708
    assert (1708, "40") in wire.updates


def test_an_entry_sensors_tamper_is_named_tamper() -> None:
    """The eufy app gives sensor_disassemble_status no title; the mechanical name
    ("Sensor disassemble") reads as an instruction, not a state."""
    for code in ("T8900", "T90E0"):
        assert ms.settings_of(code)["sensor_disassemble_status"].name == "Tamper"
