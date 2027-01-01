"""IT-001B: preserve raw countdown and distinguish intentional no deadline."""

from datetime import datetime, timedelta, timezone

import pytest
from test_action_fields import _field as field, _nested as nested
from pymbrewclient.mqtt.models import DeviceLogMessage, MqttMessage
from pymbrewclient.mqtt.proto import decode_device_log


def decode(payload: bytes) -> DeviceLogMessage:
    return decode_device_log(
        MqttMessage(
            topic="devices/logs/test",
            payload=payload,
            received_at=datetime(2024, 7, 26, tzinfo=timezone.utc),
            device_uuid="test",
        )
    )


@pytest.mark.parametrize(
    "countdown,next_action,action,ptype,pstate,phase,suppress",
    [
        (0, None, None, 5, 92, 8, True),
        (0, 0, None, 5, 92, 8, False),
        (0, 10, None, 5, 92, 8, False),
        (0, 999, None, 5, 92, 8, False),
        (0, None, 0, 5, 92, 8, False),
        (0, None, 10, 5, 92, 8, False),
        (30, 10, None, 5, 92, 8, False),
        (30, None, None, 5, 92, 8, False),
        (None, None, None, 5, 92, 8, False),
        (None, 10, None, 5, 92, 8, False),
        (0, None, None, 5, 91, 8, False),
        (0, None, None, 4, 80, 5, False),
        (0, 4, None, 4, 80, 6, False),
        (0, None, None, 2, 111, 10, False),
        (0, 51, 51, 2, 111, 10, False),
        (0, None, None, 5, 92, None, False),
        (0, None, None, None, 92, 8, False),
        (0, None, None, 5, None, 8, False),
    ],
)
def test_deadline_context(
    countdown: int | None,
    next_action: int | None,
    action: int | None,
    ptype: int | None,
    pstate: int | None,
    phase: int | None,
    suppress: bool,
) -> None:
    status = field(1, 1) + b"".join(field(n, v) for n, v in [(2, ptype), (3, pstate), (10, action)] if v is not None)
    payload = field(1, 1721993600000) + nested(2, status) + field(11, 42)
    payload += b"".join(field(n, v) for n, v in [(21, phase), (26, countdown), (28, next_action)] if v is not None)
    msg = decode(payload)
    assert msg.decode_error is None
    assert msg.next_action_deadline_suppressed is suppress
    assert msg.seconds_until_next_action == countdown
    assert msg.next_user_action == next_action
    assert msg.user_action == action
    assert msg.next_action_at == (
        None if suppress or countdown is None else msg.device_timestamp + timedelta(seconds=countdown)
    )


def test_malformed_nested_action_not_treated_as_absent() -> None:
    status = field(1, 1) + field(2, 5) + field(3, 92) + nested(10, b"x")
    msg = decode(field(1, 1721993600000) + nested(2, status) + field(11, 42) + field(21, 8) + field(26, 0))
    assert not msg.next_action_deadline_suppressed


def test_malformed_next_action_not_treated_as_absent() -> None:
    status = field(1, 1) + field(2, 5) + field(3, 92)
    msg = decode(
        field(1, 1721993600000) + nested(2, status) + field(11, 42) + field(21, 8) + field(26, 0) + nested(28, b"x")
    )
    assert not msg.next_action_deadline_suppressed
