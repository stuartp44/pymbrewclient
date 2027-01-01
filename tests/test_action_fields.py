"""Regression tests for independent action and step fields."""

from datetime import datetime, timezone

import pytest
from pymbrewclient.mqtt.models import MqttMessage
from pymbrewclient.mqtt.proto import decode_device_log

# All payloads in this file are synthetic, with no captured device data.
_TIMESTAMP_MS = 1721993600000


def _varint(value: int) -> bytes:
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def _field(number: int, value: int) -> bytes:
    return _varint(number << 3) + _varint(value)


def _nested(number: int, value: bytes) -> bytes:
    return _varint((number << 3) | 2) + _varint(len(value)) + value


@pytest.mark.parametrize("wrapped", [False, True])
@pytest.mark.parametrize(
    "step,action,next_action,previous",
    [
        (7, 44, 51, 47),
        (4, None, 8, None),
        (0, 0, 0, 0),
        (None, 44, None, None),
        (None, None, None, None),
        (7, 999, 1000, 1001),
        (8, 44, 51, 47),
        (7, 45, 51, 47),
    ],
)
def test_action_fields_are_independent(
    wrapped: bool, step: int | None, action: int | None, next_action: int | None, previous: int | None
) -> None:
    status = _field(1, 2) + _field(2, 4) + _field(3, 82)
    status += b"".join(_field(n, v) for n, v in [(8, step), (10, action)] if v is not None)
    log = _field(1, _TIMESTAMP_MS) + _nested(2, status) + _field(11, 123)
    log += b"".join(_field(n, v) for n, v in [(28, next_action), (30, previous)] if v is not None)
    payload = _field(1, 1) + _nested(3, log) + _field(4, 123) + _field(5, _TIMESTAMP_MS) if wrapped else log
    msg = decode_device_log(
        MqttMessage(
            topic="devices/logs/test",
            payload=payload,
            received_at=datetime(2024, 7, 26, 12, 0, tzinfo=timezone.utc),
            device_uuid="test",
        )
    )
    assert msg.decode_error is None
    assert (msg.current_step_index, msg.user_action, msg.next_user_action, msg.previous_user_action) == (
        step,
        action,
        next_action,
        previous,
    )
