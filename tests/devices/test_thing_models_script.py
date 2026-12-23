"""``scripts/thing_models.py``: the product-code resolution and the grouped requests of
``fetch``, and a driver failure as a HarnessError."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from anker_eufy_security.testing import SYNTHETIC

ROOT = Path(__file__).resolve().parents[2]


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "thing_models_script", ROOT / "scripts" / "thing_models.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_product_codes_fall_back_to_the_serials_model() -> None:
    """A device without ``device_new_pn`` gets its serial's catalogued model."""
    devices = [
        {"device_sn": SYNTHETIC.station_sn},
        {"device_sn": SYNTHETIC.camera_sn},
        {"device_sn": SYNTHETIC.camera_sn, "device_new_pn": "T8161"},
        {"device_sn": "ZZZZZ0000000000"},
        {"device_new_pn": "  "},
    ]
    assert _script().product_codes(devices) == sorted(
        {SYNTHETIC.station_sn[:5], SYNTHETIC.camera_sn[:5], "T8161"}
    )


class _CappedCloud:
    """A cloud that answers only the first 59 codes of a request, as eufy's did."""

    async def async_get_thing_descriptions(self, codes: Sequence[str]) -> list[Mapping[str, Any]]:
        return [{"profile": {"product_code": code}} for code in codes[:59]]


async def test_every_model_is_fetched_when_the_cloud_cuts_a_long_request_short() -> None:
    codes = [f"T{number:04}" for number in range(168)]
    things = await _script().thing_descriptions(_CappedCloud(), codes)
    assert [thing["profile"]["product_code"] for thing in things] == codes


def test_a_driver_failure_is_a_harness_error(monkeypatch: pytest.MonkeyPatch) -> None:
    script = _script()
    failing = script.node.DriverPool([sys.executable, "-c", "import sys; sys.exit(3)"], restarts=0)
    monkeypatch.setattr(script, "DRIVERS", failing)
    try:
        with pytest.raises(script.HarnessError, match=r"^node failed on X\.js: driver exit 3 "):
            script.run_driver(Path("X.js"), [])
    finally:
        failing.close()
