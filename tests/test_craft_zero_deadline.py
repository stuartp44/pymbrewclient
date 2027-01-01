"""IT-002 zero countdown is not a moving deadline."""

from datetime import timedelta
import pytest
from test_countdown_serving import decode, field, nested


@pytest.mark.parametrize(
    "ptype,state,phase,action,nxt,count,expected",
    [
        (1, 17, 1, 19, 20, 0, "action_required"),
        (1, 17, 1, 20, 21, 0, "action_required"),
        (1, 60, 4, 67, 11, 0, "action_required"),
        (1, 70, 4, 11, None, 0, "action_required"),
        (2, 108, 10, 37, None, 0, "action_required"),
        (0, 0, 0, 12, None, 0, "action_required"),
        (0, 0, 0, None, None, 0, "not_scheduled"),
        (1, 70, 4, None, None, 0, "deadline_not_provided"),
        (1, 60, 4, None, 11, 0, "estimate_uncertain"),
        (1, 12, 1, None, 17, 0, "estimate_uncertain"),
        (2, 101, 11, None, 32, 0, "estimate_uncertain"),
        (1, 16, 1, None, 7, 0, "estimate_uncertain"),
        (1, 60, 4, None, 11, 120, None),
        (1, 60, 4, None, 11, None, None),
        (1, 60, 4, 999, 11, 0, None),
        (1, 60, 4, 0, 11, 0, None),
        (1, 60, 4, None, 999, 0, None),
        (1, 999, 4, None, 11, 0, None),
        (1, 60, None, None, 11, 0, None),
        (4, 80, 5, None, 11, 0, None),
        (5, 92, 8, None, None, 0, "not_scheduled"),
        (1, 60, 4, 67, 11, 10, None),
    ],
)
def test_craft_zero_deadline(
    ptype: int | None,
    state: int | None,
    phase: int | None,
    action: int | None,
    nxt: int | None,
    count: int | None,
    expected: str | None,
) -> None:
    status = field(1, 1) + field(2, ptype) + field(3, state)
    if action is not None:
        status += field(10, action)
    payload = field(1, 1721993600000) + nested(2, status) + field(11, 42)
    payload += b"".join(field(n, v) for n, v in [(21, phase), (26, count), (28, nxt)] if v is not None)
    m = decode(payload)
    assert m.decode_error is None
    assert m.next_action_deadline_status == expected
    assert m.next_action_deadline_suppressed == (expected is not None)
    assert m.user_action == action and m.next_user_action == nxt and m.seconds_until_next_action == count
    assert m.next_action_at == (None if expected or count is None else m.device_timestamp + timedelta(seconds=count))


@pytest.mark.parametrize("malformed", [10, 28])
def test_malformed_craft_field_does_not_trigger_suppression(malformed: int) -> None:
    st = field(1, 1) + field(2, 1) + field(3, 60)
    if malformed == 10:
        st += nested(10, b"x")
    payload = field(1, 1721993600000) + nested(2, st) + field(11, 42) + field(21, 4) + field(26, 0)
    payload += nested(28, b"x") if malformed == 28 else field(28, 11)
    assert decode(payload).next_action_deadline_status is None
