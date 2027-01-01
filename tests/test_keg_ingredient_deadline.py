"""Synthetic regression tests for the ingredient pause and acknowledgment."""

from datetime import timedelta

import pytest
from test_countdown_serving import decode, field, nested


@pytest.mark.parametrize(
    "machine,state,action,previous,next_action,countdown,phase,expected",
    [
        (2, 82, 4, 28, 29, 432000, 5, "action_required"),
        (1, 82, None, 4, 29, 432000, 5, "estimate_uncertain"),
        (1, 80, None, 4, 29, 431999, 5, None),
        (2, 82, 4, 28, 29, 432000, 6, None),
        (2, 82, 4, 28, 8, 432000, 5, None),
        (2, 82, 0, 28, 29, 432000, 5, None),
        (2, 82, None, 28, 29, 432000, 5, None),
        (1, 82, None, 28, 29, 432000, 5, None),
        (2, 82, 4, 28, 29, 0, 5, None),
    ],
)
def test_ingredient_pause(
    machine: int,
    state: int | None,
    action: int | None,
    previous: int | None,
    next_action: int | None,
    countdown: int | None,
    phase: int | None,
    expected: str | None,
) -> None:
    status = field(1, machine) + field(2, 4) + field(3, state)
    if action is not None:
        status += field(10, action)
    payload = field(1, 1721993600000) + nested(2, status) + field(11, 42)
    payload += field(21, phase) + field(26, countdown) + field(28, next_action) + field(30, previous)
    msg = decode(payload)
    assert msg.decode_error is None
    assert msg.seconds_until_next_action == countdown
    assert msg.next_action_deadline_status == expected
    assert msg.next_action_deadline_suppressed == (expected is not None)
    assert msg.next_action_at == (None if expected else msg.device_timestamp + timedelta(seconds=countdown))
