"""The app facts the extractor can't read, carried from what the library already ships.

The app's request builder and native settings screens are in a packed part of the app. The
few facts the generators need from them are in ``scripts/data/carried_facts.json``: each
with its value and the file of this repository it comes from. A fact the extractor checks
against the app (a title, a page) also has the app version it was confirmed for, and another
app version stops the run until it is confirmed again. Every other fact can't be checked: it
has ``carried_from``, the app version since which it is carried unchanged, and holds for
any app version.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import gen_app_models
import gen_lock_routes
import gen_models_routing

from anker_eufy_security.p2p import messages
from app_extract import ExtractError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "scripts" / "data" / "carried_facts.json"

# Title-file rules of the generator (``gen_models_join``) -> the text each needs.
_RULES: dict[str, str | None] = {
    "variants": "primary",
    "structured": "source",
    "units": "unit",
    "excluded": "source",
    "switches": "source",
    "screen_values": "source",
    "domains": "source",
    "object_writes": "source",
    "switch_writes": "type",
    "bool_switches": "source",
    "read_only": "source",
    "read_empty": "source",
    "defaults": "source",
    "advanced": "note",
    "meanings": "source",
    "flag_meanings": "source",
    "radar_zones": "source",
    "param_values": "source",
    "held_members": None,  # a list of the members
}
_SECTIONS = (
    "value_fields",
    "request_cases",
    "screen_senders",
    "screen_forms",
    "remote_config",
    "models",
    "titles",
    "cards",
    "pages",
    "shown",
    "labels",
    "chimes",
    "locks",
    "products",
    *_RULES,
)
_VALUE_FIELDS = {"all": "ECB_VALUE_FIELDS"}  # the whole table of p2p.messages
_REMOTE_CONFIG = (
    "template_version",
    "hb3_support_cross_tracking",
    "esl_support_hkdf_8502_version",
    "esl_support_hkdf_8502_wifi_version",
)
_KEYS = {"value", "source", "app_version"}
_CARRIED_KEYS = {"value", "source", "carried_from"}
_CHECKED = ("titles", "pages")  # the sections the extractor checks against the app
_LOCK_KEYS = {"prefix", "serial_char", "p2p", "plain_1961", "mqtt", "ecdh_param", "hkdf"}
_HKDF_KEYS = {"main_key", "main", "wifi_key", "wifi"}


@dataclass(frozen=True)
class Carried:
    """The facts' values, by command id, Remote Config key, product code (``models``,
    ``chimes``, ``locks``,
    ``products``) or setting identifier; ``rules`` by rule, then identifier."""

    cases: dict[str, Any]
    senders: dict[str, Any]
    screen_forms: dict[str, Any]
    remote_config: dict[str, Any]
    models: dict[str, Any]
    titles: dict[str, Any]
    cards: dict[str, Any]
    pages: dict[str, str | None]
    shown: dict[str, list[str]]
    labels: dict[str, dict[str, Any]]
    chimes: dict[str, dict[str, Any]]
    locks: dict[str, dict[str, Any]]
    products: dict[str, dict[str, Any]]
    rules: dict[str, dict[str, Any]]


def load(path: Path, version: str) -> Carried:
    """The facts file at ``path``, every fact confirmed for app ``version``."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise ExtractError(f"{path.name}: not readable ({err})") from err
    if (
        not isinstance(doc, dict)
        or doc.keys() != set(_SECTIONS)
        or not all(isinstance(facts, dict) for facts in doc.values())
    ):
        raise ExtractError(f"{path.name}: needs the sections {', '.join(_SECTIONS)}")
    causes: list[str] = []
    values: dict[str, dict[str, Any]] = {}
    for section in _SECTIONS:
        values[section] = {}
        for key, fact in doc[section].items():
            cause = _unconfirmed(section, fact, version) or _malformed(section, key, fact["value"])
            if cause:
                causes.append(f"{path.name}: {section} {key}: {cause}")
            else:
                values[section][key] = fact["value"]
    if not causes and values["value_fields"] != _VALUE_FIELDS:
        causes.append(f"{path.name}: value_fields: expected {_VALUE_FIELDS}")
    causes += [
        f"{path.name}: remote_config: no {key}"
        for key in _REMOTE_CONFIG
        if key not in doc["remote_config"]
    ]
    causes += [
        f"{path.name}: locks {key}: no fact for the other serials of {lock['prefix']}"
        for key, lock in values["locks"].items()
        if lock["prefix"] not in doc["locks"]
    ]
    if causes:
        raise ExtractError(*causes)
    entries = values["remote_config"]
    template = entries.pop("template_version")
    return Carried(
        values["request_cases"],
        values["screen_senders"],
        values["screen_forms"],
        {"template_version": template, "entries": entries},
        values["models"],
        values["titles"],
        values["cards"],
        values["pages"],
        values["shown"],
        values["labels"],
        values["chimes"],
        values["locks"],
        values["products"],
        {rule: values[rule] for rule in _RULES},
    )


def _unconfirmed(section: str, fact: Any, version: str) -> str | None:
    """Why a fact of ``section`` can't be used for app ``version``, or None."""
    if isinstance(fact, dict) and fact.keys() == _CARRIED_KEYS and section in _CHECKED:
        return "the extractor checks it, so it needs app_version, not carried_from"
    if not isinstance(fact, dict) or fact.keys() not in (_KEYS, _CARRIED_KEYS):
        return f"needs {', '.join(sorted(_KEYS))} (or carried_from for app_version)"
    if not (ROOT / str(fact["source"])).is_file():
        return f"its source {fact['source']} does not exist"
    if "app_version" in fact and fact["app_version"] != version:
        return f"confirmed for app {fact['app_version']}, not {version}"
    return None


def _malformed(section: str, key: str, value: Any) -> str | None:
    """Why a fact's value is none its section can hold, or None. The screen forms are
    checked against the app's frame forms by ``gen_models_routing.parse``."""
    if section == "remote_config":
        fits = type(value) is int if key == "template_version" else isinstance(value, str)
    elif section == "request_cases":
        fits = _sends(value) or value == {"sent": False}
    elif section == "screen_senders":
        fits = isinstance(value, list) and all(map(_sends, value))
    elif section == "models":
        fits = _model(value)
    elif section == "titles":
        fits = _title(value)
    elif section == "held_members":
        fits = _texts(value)
    elif section in _RULES:
        fits = isinstance(value, dict) and _text(value.get(_RULES[section]))
        fits = fits and (section not in ("read_empty", "defaults") or "value" in value)
        fits = fits and (section != "defaults" or _texts(value.get("models")))
    elif section == "pages":
        fits = value is None or _text(value)
    elif section == "labels":
        fits = _labels(value)
    elif section == "cards":
        fits = _texts(value)
    elif section == "shown":
        fits = value == [] or _texts(value)
    elif section == "chimes":
        fits = (
            isinstance(value, dict)
            and value.keys() == {"volume_max", "repeater"}
            and type(value["volume_max"]) is int
            and isinstance(value["repeater"], bool)
        )
    elif section == "locks":
        fits = _lock(key, value)
    elif section == "products":
        fits = (
            gen_app_models.PREFIX.fullmatch(key) is not None
            and isinstance(value, dict)
            and value.keys() == {"constant", "device_type", "station", "no_view_mode"}
            and (value["constant"] is None or _text(value["constant"]))
            and (value["device_type"] is None or type(value["device_type"]) is int)
            and isinstance(value["station"], bool)
            and isinstance(value["no_view_mode"], bool)
        )
    else:
        fits = True
    return None if fits else f"no value for this section: {value!r}"


def _sends(case: Any) -> bool:
    """Whether a case says how the app sends a command: a request type, or that it does."""
    return isinstance(case, dict) and (case.get("sent") is True or type(case.get("msgType")) is int)


def _text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _texts(value: Any) -> bool:
    return isinstance(value, list) and value != [] and all(map(_text, value))


def _title(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and _text(value.get("title"))
        and isinstance(value.get("in_bundle", True), bool)
    )


def _labels(value: Any) -> bool:
    """Whether a fact gives option titles (value -> title): of every model, and of single
    ones."""
    return (
        isinstance(value, dict)
        and value.keys() == {"titles", "models"}
        and isinstance(value["models"], dict)
        and all(
            isinstance(titles, dict) and all(map(_text, titles.values()))
            for titles in (value["titles"], *value["models"].values())
        )
    )


def _gate(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.keys() == {"when", "shows", "page"}
        and isinstance(value["when"], dict)
        and all(map(_text, value["when"].values()))
        and isinstance(value["shows"], list)
        and value["shows"] != []
        and all(map(_text, value["shows"]))
        and _text(value["page"])
    )


def _lock(key: str, value: Any) -> bool:
    """Whether a fact is a lock row ``gen_lock_routes`` takes, under its own key: the product
    code, and for the row of one serial character ``_`` and that character."""
    if not isinstance(value, dict) or value.keys() != _LOCK_KEYS:
        return False
    char, hkdf, param = value["serial_char"], value["hkdf"], value["ecdh_param"]
    if char is not None and not (
        isinstance(char, list) and len(char) == 2 and type(char[0]) is int and _text(char[1])
    ):
        return False
    if (
        key != str(value["prefix"]) + (f"_{char[1]}" if char else "")
        or not isinstance(value["plain_1961"], bool)
        or not (value["p2p"] is None or _text(value["p2p"]))
        or not _text(value["mqtt"])
        or not (param is None or type(param) is int)
        or not (
            hkdf is None
            or (
                isinstance(hkdf, dict)
                and hkdf.keys() == _HKDF_KEYS
                and all(map(_text, hkdf.values()))
            )
        )
    ):
        return False
    try:
        gen_lock_routes.row(key, value, {})
    except SystemExit:  # a service or MQTT rule it does not know
        return False
    return True


def _model(value: Any) -> bool:
    """Whether a model's fact says which screens it has, their gates and its own titles."""
    return (
        isinstance(value, dict)
        and value.keys() == {"ui", "gates", "titles"}
        and value["ui"] in ("rn", "native", "unproven")
        and isinstance(value["gates"], list)
        and all(map(_gate, value["gates"]))
        and isinstance(value["titles"], dict)
        and all(map(_title, value["titles"].values()))
    )


def titles_doc(facts: Carried, english: Collection[str]) -> dict[str, Any]:
    """The setting-title input (``gen_models_join``) of the carried titles, each found in the
    app's ``english`` texts in any case, or marked ``"in_bundle": false``: shown by a native
    screen, whose texts we don't read."""
    texts = {text.strip().casefold() for text in english}
    causes = []

    def checked(where: str, titles: Mapping[str, Any]) -> dict[str, Any]:
        for ident, row in titles.items():
            if row.get("in_bundle", True) and row["title"].casefold() not in texts:
                causes.append(f"{where}: {ident}: no text {row['title']!r} in the app")
        return {
            ident: {key: value for key, value in row.items() if key != "in_bundle"}
            for ident, row in titles.items()
        }

    doc: dict[str, Any] = {
        "titles": checked("titles", facts.titles),
        "models": {},
        "native_models": {},
        **facts.rules,
    }
    for code, model in facts.models.items():
        own = doc["models" if model["ui"] == "rn" else "native_models"]
        own[code] = checked(f"titles of {code}", model["titles"])
    if causes:
        raise ExtractError(*causes)
    return doc


def labels_doc(facts: Carried, codes: Collection[str]) -> dict[str, Any]:
    """The option-title input (``gen_models_join``) of the models ``codes``. An option
    without a carried title gets the thing description's."""
    return {
        code: {
            ident: [
                {"ui": value, "app": title}
                for value, title in (fact["titles"] | fact["models"].get(code, {})).items()
            ]
            for ident, fact in facts.labels.items()
        }
        for code in codes
    }


def routing_doc(
    facts: Carried, forms: Mapping[str, Collection[int]], caller_channel: Collection[int]
) -> dict[str, Any]:
    """The routing input (``gen_models_routing``) of the app's frame forms and the facts.

    ``unproven`` lists the commands that have a frame form the library sends and no request
    case: nothing shows whether the app sends them. A case ``"sent": false`` says it does not.
    """
    native: dict[str, dict[str, Any]] = {n: {"cmds": sorted(ids)} for n, ids in forms.items()}
    native["json_text"]["caller_channel_cmds"] = sorted(caller_channel)
    cases = {
        str(cmd): {"msgType": 10, "reader": "flag" if f.flag else "int", "field": f.name}
        for cmd, f in messages.ECB_VALUE_FIELDS.items()
    } | facts.cases
    unproven = {
        cmd
        for name, ids in forms.items()
        if name in gen_models_routing.SENT_FORMS or name in gen_models_routing.WRAPPERS.values()
        for cmd in ids
        if str(cmd) not in cases
    }
    return {
        "native": {"forms": native},
        "executor": {"cases": {c: case for c, case in cases.items() if case != {"sent": False}}},
        "screens": {"senders": facts.senders, "forms": facts.screen_forms},
        "unproven": sorted(unproven),
    }
