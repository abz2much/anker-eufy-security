"""The frame forms read from the app's native send functions."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from .fakes import FORMS, SENDERS, fake_library, numbered

frames: Any = importlib.import_module("app_extract.frames")
ExtractError: Any = importlib.import_module("app_extract").ExtractError


def test_each_probe_names_its_group() -> None:
    assert frames.SENDERS == SENDERS
    found = frames.read(fake_library(numbered(FORMS)))
    assert found.forms == {name: frozenset(ids) for name, ids in FORMS.items()}
    assert found.caller_channel == {1204, 1271}


def test_functions_that_disagree_are_refused() -> None:
    moved = numbered(FORMS) | {1250: numbered(FORMS)[1400]}
    with pytest.raises(ExtractError, match="1250"):
        frames.read(fake_library(numbered(FORMS), second=moved))


def test_two_probes_in_one_group_are_refused() -> None:
    merged = numbered(FORMS) | {1249: numbered(FORMS)[1400]}
    with pytest.raises(ExtractError, match="ecb_value"):
        frames.read(fake_library(merged, second=merged))


def test_a_sender_with_more_parameters_is_found() -> None:
    longer = (f"{SENDERS[0]}PKc", f"{SENDERS[1]}iS1_")  # app 6.1.61
    found = frames.read(fake_library(numbered(FORMS), names=longer))
    assert found.forms == {name: frozenset(ids) for name, ids in FORMS.items()}


def test_a_switch_whose_first_id_is_set_further_from_its_jump_is_read() -> None:
    found = frames.read(fake_library(numbered(FORMS), pad=7))  # 60 bytes, as in app 6.1.61
    assert found.forms == {name: frozenset(ids) for name, ids in FORMS.items()}
    assert found.caller_channel == {1204, 1271}


def test_a_missing_function_is_named() -> None:
    with pytest.raises(ExtractError, match="sendRTCSessionCommand"):
        frames.read(fake_library(numbered(FORMS), names=(SENDERS[0], "other")))


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"not a library",
        fake_library(numbered(FORMS), shape=False),
        fake_library(numbered(FORMS))[:0x3010],
    ],
)
def test_another_shape_is_refused(data: bytes) -> None:
    with pytest.raises(ExtractError):
        frames.read(data)


def test_a_header_with_an_offset_past_any_file_is_refused() -> None:
    library = bytearray(fake_library(numbered(FORMS)))
    library[40:48] = b"\xff" * 8  # the section headers' file offset
    with pytest.raises(ExtractError, match="not readable"):
        frames.read(bytes(library))


def test_another_entry_size_is_refused() -> None:
    with pytest.raises(ExtractError, match=r"sendP2PSessionCommand.*another shape"):
        frames.read(fake_library(numbered(FORMS), load=0x38685800))  # ldrb
