"""Keep raw countdown and contain datetime arithmetic overflow."""

from datetime import datetime, timedelta, timezone
import pytest
from test_countdown_serving import decode, field, nested


def payload(countdown: int | None, timestamp: int = 1721993600000, malformed: bool = False) -> bytes:
    status = field(1, 1) + field(2, 4) + field(3, 80)
    if malformed:
        status += b"\x80"
    return field(1, timestamp) + nested(2, status) + field(11, 42) + field(21, 5) + field(26, countdown) + field(28, 29)


@pytest.mark.parametrize("countdown", [0, 1, 432000, 2**32 - 1])
def test_representable_deadline_unchanged(countdown: int | None) -> None:
    msg = decode(payload(countdown))
    assert msg.decode_error is None
    assert msg.seconds_until_next_action == countdown
    assert msg.next_action_at == msg.device_timestamp + timedelta(seconds=countdown)
    assert not msg.next_action_deadline_suppressed


@pytest.mark.parametrize(
    "countdown,timestamp",
    [
        (2**64 - 1, 1721993600000),
        (999999999 * 86400, 1721993600000),
        (1, 253402300799000),
        (2**32 - 1, 253402300799000),
    ],
)
def test_unrepresentable_deadline_contained(countdown: int | None, timestamp: int) -> None:
    msg = decode(payload(countdown, timestamp))
    assert msg.decode_error == "Next action deadline out of datetime range"
    assert msg.seconds_until_next_action == countdown
    assert msg.telemetry_fields[26] == [countdown]
    assert msg.next_action_at is None
    assert not msg.next_action_deadline_suppressed
    assert decode(payload(30)).decode_error is None


def test_last_representable_second() -> None:
    msg = decode(payload(1, 253402300798000))
    assert msg.decode_error is None
    assert msg.next_action_at == datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)


def test_prior_decode_error_preserved() -> None:
    msg = decode(payload(2**64 - 1, malformed=True))
    assert msg.decode_error.startswith("Nested state decode failed:")
    assert msg.next_action_at is None
    assert msg.seconds_until_next_action == 2**64 - 1
