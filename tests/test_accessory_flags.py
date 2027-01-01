"""Synthetic regression tests for reported accessory flags."""

from datetime import datetime, timezone

import pytest
from pymbrewclient.mqtt.models import DeviceLogMessage, MqttMessage
from pymbrewclient.mqtt.proto import decode_device_log
from test_action_fields import _field, _nested

TIMESTAMP_MS = 1721993600000
FLAGS = [(22, "trubcontainer_present"), (23, "pressure_relief_present"), (27, "pressurizer_present")]


def decode(payload: bytes, serial: str = "test") -> DeviceLogMessage:
    return decode_device_log(
        MqttMessage(
            topic="devices/logs/" + serial,
            payload=payload,
            received_at=datetime(2024, 7, 26, tzinfo=timezone.utc),
            device_uuid=serial,
        )
    )


@pytest.mark.parametrize("num,name", FLAGS)
@pytest.mark.parametrize(
    "values,expected",
    [([], None), ([0], False), ([1], True), ([2], None), ([0, 1], None), ([1, 1], True), ([0, 0], False)],
)
def test_flag_presence(num: int, name: str, values: list[int], expected: bool | None) -> None:
    data = _field(1, TIMESTAMP_MS) + b"".join(_field(num, v) for v in values)
    msg = decode(data)
    assert msg.decode_error is None
    assert msg.machine_type is None
    assert getattr(msg, name) is expected
    assert msg.telemetry_fields.get(num, []) == values
    for n, other in FLAGS:
        if n != num:
            assert getattr(msg, other) is None


@pytest.mark.parametrize("num,name", FLAGS)
def test_wrong_wire_type(num: int, name: str) -> None:
    msg = decode(_field(1, TIMESTAMP_MS) + _nested(num, b"x"))
    assert msg.decode_error is None
    assert getattr(msg, name) is None
    assert msg.telemetry_fields[num] == [b"x"]
    assert msg.machine_type is None


@pytest.mark.parametrize("serial", ["2403B-test", "2403K-test", "unknown"])
def test_wrapped_flags_independent_of_identity(serial: str) -> None:
    log = _field(1, TIMESTAMP_MS) + _field(22, 0) + _field(23, 1) + _field(27, 0)
    payload = _field(1, 7) + _nested(3, log) + _field(4, 42) + _field(5, TIMESTAMP_MS)
    msg = decode(payload, serial)
    assert msg.decode_error is None
    assert (msg.trubcontainer_present, msg.pressure_relief_present, msg.pressurizer_present) == (False, True, False)
    assert msg.machine_type is None and msg.device_uuid == serial and msg.session_id == 42


def test_cli_preserves_false_and_drops_unknown() -> None:
    from pymbrewclient.cli import curate_device_log_output

    msg = decode(_field(1, TIMESTAMP_MS) + _field(22, 0) + _field(23, 1))
    output = curate_device_log_output(msg)
    assert output["trubcontainer_present"] is False
    assert output["pressure_relief_present"] is True
    assert "pressurizer_present" not in output
    assert "machine_type" not in output and "machine_type_name" not in output
