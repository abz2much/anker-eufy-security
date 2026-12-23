"""The app model generator: product categories, the carried constants and types."""

from __future__ import annotations

import importlib.util
import json
import sys
from itertools import pairwise
from pathlib import Path
from types import ModuleType

import pytest

from anker_eufy_security.devices.app_models import (
    APP_MODELS,
    APP_NO_VIEW_MODE,
    APP_STATIONS,
    APP_VERSION,
)
from anker_eufy_security.devices.types import MODELS

ROOT = Path(__file__).resolve().parents[2]
_DATA = ROOT / ".work" / "tools" / "data"


def _product(
    constant: str | None = None, device_type: int | None = None, **checks: bool
) -> dict[str, object]:
    flags = {"station": False, "no_view_mode": False} | checks
    return {"constant": constant, "device_type": device_type, **flags}


# Made-up inputs in the shape of the extractor's product file and the app's configuration.
_PRODUCTS: dict[str, dict[str, object]] = {
    "T9001": _product("STATION_9", 10009, station=True),
    "T9101": _product("CAMERA9X", 7, station=True),
    "T9102": _product("CAMERA9X_PRO", 7),
    "T9201": _product("DOORBELL_9", no_view_mode=True),
}
_DEVICE_CONFIG = json.dumps(
    {
        "Base": {"parent": None},
        "Camera": {"parent": "Base"},
        "BatteryCamera": {"parent": "Camera"},
        "VideoDoorbell": {"parent": "Camera"},
        "Sensor": {"parent": "Base"},
        "SirenSensor": {"parent": "Sensor"},
        "Scale": {"parent": "Base"},
        "Tools": {"parent": "Base"},  # a category label shaped like a serial prefix
        "T9201": {"parent": "VideoDoorbell"},
        "T9301": {"parent": "BatteryCamera"},
        "T9301E": {"parent": "T9301"},
        "T9401": {"parent": "T9402"},
        "T9402": {"parent": "BatteryCamera"},
        "t9501": {"parent": "base"},
        "TONVIF": {"parent": "Camera"},
    }
)


@pytest.fixture
def gen(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """``scripts/gen_app_models.py``, registered in ``sys.modules`` for this test only."""
    spec = importlib.util.spec_from_file_location(
        "gen_app_models", ROOT / "scripts" / "gen_app_models.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("constant", "kind"),
    [
        ("STATION_NVR", "station"),
        ("KEYPAD_85A3", "keypad"),
        ("WIFI_LOCK_NO_FINGER", "lock"),
        ("BATTERY_DOORBELL_8210", "doorbell"),
        ("INDOOR_SIREN_SENSOR", "other"),
        ("DOORBELL_CHIME_8028", "other"),
        ("PANIC_SENSOR_T90P0", "sensor"),
        ("CAMERA2C_PRO", "camera"),
        ("BATTERY_SOLO_CAM_8170", "camera"),
        ("FLOODLIGHT_E_2K", "camera"),
        ("WALLLIGHT_T84A1", "camera"),
        ("TRACKER_87B0", "other"),
        ("LIGHT_8L00", "other"),
    ],
)
def test_a_constant_name_reads_as_a_kind(gen: ModuleType, constant: str, kind: str) -> None:
    assert gen.kind_of(constant) == kind


@pytest.mark.parametrize(
    ("categories", "kind"),
    [
        (("HomeBase",), "station"),
        (("VideoDoorbell", "Camera"), "doorbell"),
        (("VideoSmartLock", "Camera"), "lock"),
        (("SmartLock",), "lock"),
        (("SirenSensor", "Sensor"), "other"),
        (("MotionSensor", "Sensor"), "sensor"),
        (("IndoorCamera", "WiredCamera", "Camera"), "camera"),
        (("SmartTracker",), "other"),
        ((), None),
    ],
)
def test_a_product_category_reads_as_a_kind(
    gen: ModuleType, categories: tuple[str, ...], kind: str | None
) -> None:
    assert gen.category_kind(categories) == kind


def test_the_device_configuration_gives_each_product_its_categories(gen: ModuleType) -> None:
    assert gen.categories(_DEVICE_CONFIG) == {
        "T9201": ("VideoDoorbell", "Camera"),
        "T9301": ("BatteryCamera", "Camera"),
        "T9401": ("BatteryCamera", "Camera"),  # filed under another product
        "T9402": ("BatteryCamera", "Camera"),
        "T9501": (),
    }


def test_a_parent_cycle_is_refused(gen: ModuleType) -> None:
    cycle = json.dumps({"T9001": {"parent": "T9002"}, "T9002": {"parent": "T9001"}})
    with pytest.raises(ValueError, match="cycle"):
        gen.categories(cycle)


def _build(gen: ModuleType, **extra: object) -> list[tuple[object, ...]]:
    args = {
        "constants": {p: v["constant"] for p, v in _PRODUCTS.items()},
        "types": {p: v["device_type"] for p, v in _PRODUCTS.items() if v["device_type"]},
        "categorised": gen.categories(_DEVICE_CONFIG),
    }
    return list(gen.build(**args | extra))


def test_the_inputs_build_one_row_per_prefix_any_of_them_names(gen: ModuleType) -> None:
    assert _build(gen) == [
        ("T9001", "STATION_9", "station", 10009, ()),
        ("T9101", "CAMERA9X", "camera", 7, ()),
        ("T9102", "CAMERA9X_PRO", "camera", 7, ()),
        ("T9201", "DOORBELL_9", "doorbell", None, ("VideoDoorbell", "Camera")),
        ("T9301", None, "camera", None, ("BatteryCamera", "Camera")),
        ("T9401", None, "camera", None, ("BatteryCamera", "Camera")),
        ("T9402", None, "camera", None, ("BatteryCamera", "Camera")),
        ("T9501", None, "other", None, ()),
    ]


def test_the_category_overrides_the_constants_name(gen: ModuleType) -> None:
    rows = _build(gen, categorised={"T9101": ("VideoDoorbell", "Camera")})
    assert ("T9101", "CAMERA9X", "doorbell", 7, ("VideoDoorbell", "Camera")) in rows


def test_a_keypad_under_the_generic_sensor_category_stays_a_keypad(gen: ModuleType) -> None:
    constants = {"T9601": "KEYPAD_9", "T9602": "SENSOR_9"}
    categorised = {"T9601": ("Sensor",), "T9602": ("Sensor",)}
    assert _build(gen, constants=constants, types={}, categorised=categorised) == [
        ("T9601", "KEYPAD_9", "keypad", None, ("Sensor",)),
        ("T9602", "SENSOR_9", "sensor", None, ("Sensor",)),
    ]


def test_a_device_type_alone_gives_a_row(gen: ModuleType) -> None:
    rows = _build(gen, constants={}, types={"T9702": 27}, categorised={})
    assert rows == [("T9702", None, "other", 27, ())]


def test_the_rendered_module_holds_the_rows(gen: ModuleType, tmp_path: Path) -> None:
    rows = [
        ("T9001", "STATION_9", "station", 10009, ()),
        ("T9101", None, "camera", None, ("Camera",)),
        ("T9201", "DOORBELL_9", "doorbell", 5, ("VideoDoorbell", "Camera")),
    ]
    namespace: dict[str, object] = {}
    text = gen.render(rows, "9.9.9", frozenset({"T9001", "T9002"}), frozenset({"T9201"}))
    exec(compile(text, "app_models", "exec"), namespace)  # noqa: S102
    assert (namespace["APP_VERSION"], namespace["APP_MODELS"]) == ("9.9.9", tuple(rows))
    assert namespace["APP_STATIONS"] == frozenset({"T9001", "T9002"})
    assert namespace["APP_NO_VIEW_MODE"] == frozenset({"T9201"})


def test_the_committed_module_is_in_the_catalogue() -> None:
    assert len(APP_MODELS) > 150
    assert {prefix for prefix, *_ in APP_MODELS} <= set(MODELS)
    assert len({prefix for prefix, *_ in APP_MODELS}) == len(APP_MODELS)
    assert APP_STATIONS
    assert set(APP_STATIONS) <= set(MODELS)
    assert APP_NO_VIEW_MODE
    assert set(APP_NO_VIEW_MODE) <= set(MODELS)


def _inputs(
    tmp_path: Path,
    *,
    products: object = _PRODUCTS,
    config: str = _DEVICE_CONFIG,
    version: str = "9.9.9",
) -> list[str]:
    listed, configured = tmp_path / "products.json", tmp_path / "config.json"
    doc = {"source": {"app_version": version, "build": 1}, "products": products}
    listed.write_text(json.dumps(doc), encoding="utf-8")
    configured.write_text(config, encoding="utf-8")
    return ["--products", str(listed), "--device-config", str(configured)]


@pytest.mark.parametrize("name", ["products.json", "config.json"])
@pytest.mark.parametrize("text", [None, "{", "[]", '{"T9001": 1}'])
def test_an_input_that_can_not_be_read_exits_2_and_is_named(
    gen: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
    text: str | None,
) -> None:
    args, out = _inputs(tmp_path), tmp_path / "out.py"
    (tmp_path / name).unlink()
    if text is not None:
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert gen.main([*args, "--out", str(out)]) == 2
    assert name in capsys.readouterr().err
    assert not out.exists()


def test_the_app_version_is_the_inputs(gen: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "out.py"
    assert gen.main([*_inputs(tmp_path), "--out", str(out)]) == 0
    assert 'APP_VERSION: Final = "9.9.9"' in out.read_text(encoding="utf-8")


def test_no_rows_are_refused_and_nothing_is_written(gen: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "out.py"
    assert gen.main([*_inputs(tmp_path, products={}, config="{}"), "--out", str(out)]) == 1
    assert not out.exists()


@pytest.mark.parametrize(
    ("check", "written"),
    [
        (
            "station",
            'APP_STATIONS: Final[frozenset[str]] = frozenset({\n    "T9001",\n    "T9101",\n})',
        ),
        ("no_view_mode", 'APP_NO_VIEW_MODE: Final[frozenset[str]] = frozenset({\n    "T9201",\n})'),
    ],
)
def test_a_check_without_a_prefix_is_refused_and_nothing_is_written(
    gen: ModuleType, tmp_path: Path, check: str, written: str
) -> None:
    out = tmp_path / "out.py"
    none = {prefix: {**product, check: False} for prefix, product in _PRODUCTS.items()}
    assert gen.main([*_inputs(tmp_path, products=none), "--out", str(out)]) == 1
    assert not out.exists()
    assert gen.main([*_inputs(tmp_path), "--out", str(out)]) == 0
    assert written in out.read_text(encoding="utf-8")


def test_a_shrinking_catalogue_needs_allow_shrink(gen: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "out.py"
    rows = [(f"T9{n:03d}", f"CAMERA_{n}", "camera", None, ()) for n in range(20)]
    before = gen.render(rows, "9.9.8", frozenset({"T9000"}), frozenset({"T9001"}))
    out.write_text(before, encoding="utf-8")
    args = [*_inputs(tmp_path), "--out", str(out)]
    assert gen.main(args) == 1  # 8 rows against 20
    assert out.read_text(encoding="utf-8") == before
    assert gen.main([*args, "--allow-shrink"]) == 0
    assert out.read_text(encoding="utf-8").count('    ("T') == 8


def test_a_drop_within_the_margin_is_written(gen: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "out.py"
    gen.main([*_inputs(tmp_path, version="9.9.8"), "--out", str(out)])
    # the same rows again are within the margin
    assert gen.main([*_inputs(tmp_path), "--out", str(out)]) == 0
    assert 'APP_VERSION: Final = "9.9.9"' in out.read_text(encoding="utf-8")


def test_check_compares_and_writes_nothing(gen: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "out.py"
    args = [*_inputs(tmp_path), "--out", str(out)]
    assert gen.main([*args, "--check"]) == 1
    assert not out.exists()
    assert gen.main(args) == 0
    assert gen.main([*args, "--check"]) == 0


def test_the_carried_products_give_the_committed_list(gen: ModuleType, tmp_path: Path) -> None:
    """With the committed categories in place of the app's configuration, which is private."""
    facts = json.loads((ROOT / "scripts" / "data" / "carried_facts.json").read_text("utf-8"))
    products = {prefix: fact["value"] for prefix, fact in facts["products"].items()}
    config: dict[str, dict[str, str]] = {}
    for prefix, _, _, _, categories in APP_MODELS:
        chain = [prefix, *categories, "Base"]
        config |= {name: {"parent": parent} for name, parent in pairwise(chain)}
    inputs = _inputs(tmp_path, products=products, config=json.dumps(config), version=APP_VERSION)
    assert gen.main([*inputs, "--check"]) == 0


@pytest.mark.skipif(
    not all(
        p.is_file() for p in (_DATA / "app_products.json", _DATA / "device_configuration.json")
    ),
    reason="needs the private app inputs (scripts/extract_app.py)",
)
def test_the_committed_model_list_is_what_the_app_inputs_give(gen: ModuleType) -> None:
    assert gen.main(["--check"]) == 0
