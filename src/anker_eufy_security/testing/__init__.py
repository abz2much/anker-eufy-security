"""Supported test doubles for code built on this library (a Home Assistant integration).

Never imported by the package itself: import it from a test suite only.

- :data:`SYNTHETIC`: the synthetic identities (serials, DID, keys, account) the fakes
  use; never a real identifier.
- :class:`FakeStation`: a HomeBase speaking PPPP/XZYH on loopback, handshake to media.
- :class:`FakeQuickResponses`: a doorbell's quick responses behind the fake station
  (``FakeStation.quick_responses``): it answers the list query and the play in the eufy
  app's forms only and records any other form in ``FakeStation.quick_response_refused``.
- :class:`FakeCloud`: the eufy cloud answered below the HTTP envelope.
- :func:`v1_still`, :func:`v2_still`: a JPEG as an obfuscated V1 or V2 eufy still.
- :func:`warm_store`: a cache document as after one login.
- :func:`build_eufy_security`: a real :class:`~anker_eufy_security.EufySecurity` wired
  to the fakes.
- :func:`short_timeouts`: the library's hardware waits shortened for a test.
- :func:`mode_list_params`, :func:`schedule_params`: a station's mode list and schedule
  as parameter values, for the fake station's dump or the cloud's copy.
- :mod:`.mqtt` (import it directly): :func:`~.mqtt.make_mqtt_pki`, a throwaway PKI whose
  :meth:`~.mqtt.MqttTestPki.register_answer` the fake cloud issues as the MQTT certificate
  (``FakeCloud(mqtt_answer=...)``), and :class:`~.mqtt.FakeMqttBroker`, a loopback MQTT
  broker for :class:`~anker_eufy_security.mqtt.client.EufyMqttClient`.
"""

from __future__ import annotations

from .cloud import (
    FakeCloud,
    build_eufy_security,
    camera_device,
    security_device,
    security_station,
    station_device,
    warm_store,
)
from .quick_response import FakeQuickResponses
from .station import FakeStation, v1_still, v2_still
from .station_config import mode_list_params, schedule_params
from .synthetic import SYNTHETIC, Synthetic
from .timeouts import short_timeouts

__all__ = [
    "SYNTHETIC",
    "FakeCloud",
    "FakeQuickResponses",
    "FakeStation",
    "Synthetic",
    "build_eufy_security",
    "camera_device",
    "mode_list_params",
    "schedule_params",
    "security_device",
    "security_station",
    "short_timeouts",
    "station_device",
    "v1_still",
    "v2_still",
    "warm_store",
]
