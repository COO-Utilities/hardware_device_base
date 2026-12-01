"""Unit tests for HardwareSensorBase and HardwareMotionBase."""
import pytest

from hardware_device_base import HardwareDeviceBase
from hardware_sensor_base import HardwareSensorBase
from hardware_motion_base import HardwareMotionBase


class _DeviceMethods:
    """The four methods every HardwareDeviceBase subclass must implement."""

    def connect(self, *args, **kwargs):
        self._set_connected(True)

    def disconnect(self):
        self._set_connected(False)

    def _send_command(self, *args, **kwargs):
        return True

    def _read_reply(self):
        return None


class DummySensor(_DeviceMethods, HardwareSensorBase):
    def get_atomic_value(self, item=""):
        return {"temp": 21.5}.get(item)


MOTION_METHODS = {
    "close_loop": lambda self: True,
    "is_loop_closed": lambda self: True,
    "home": lambda self: True,
    "is_homed": lambda self: True,
    "get_pos": lambda self, *a, **k: 1.0,
    "set_pos": lambda self, *a, **k: True,
    "get_limits": lambda self: {"1": (0.0, 10.0)},
}

DummyStage = type("DummyStage", (_DeviceMethods, HardwareMotionBase), dict(MOTION_METHODS))


# --- sensor ------------------------------------------------------------------

def test_sensor_base_is_abstract():
    with pytest.raises(TypeError):
        HardwareSensorBase(log=False)  # pylint: disable=abstract-class-instantiated


def test_sensor_requires_get_atomic_value():
    class NoValue(_DeviceMethods, HardwareSensorBase):
        pass

    with pytest.raises(TypeError):
        NoValue(log=False)  # pylint: disable=abstract-class-instantiated


def test_sensor_concrete_subclass():
    sensor = DummySensor(log=False)
    assert isinstance(sensor, HardwareDeviceBase)
    assert sensor.get_atomic_value("temp") == 21.5
    assert sensor.get_atomic_value("missing") is None
    sensor.connect()
    assert sensor.is_connected()


# --- motion ------------------------------------------------------------------

def test_motion_base_is_abstract():
    with pytest.raises(TypeError):
        HardwareMotionBase(log=False)  # pylint: disable=abstract-class-instantiated


@pytest.mark.parametrize("missing", sorted(MOTION_METHODS))
def test_motion_requires_each_abstract_method(missing):
    methods = {k: v for k, v in MOTION_METHODS.items() if k != missing}
    cls = type("PartialStage", (_DeviceMethods, HardwareMotionBase), methods)
    with pytest.raises(TypeError, match=missing):
        cls(log=False)


def test_motion_concrete_subclass():
    stage = DummyStage(log=False)
    assert isinstance(stage, HardwareDeviceBase)
    assert stage.home() and stage.is_homed()
    assert stage.close_loop() and stage.is_loop_closed()
    assert stage.set_pos(1.0)
    assert stage.get_pos() == 1.0
    assert stage.get_limits() == {"1": (0.0, 10.0)}


def test_motion_inherits_device_helpers(capsys):
    stage = DummyStage(log=False)
    assert stage.validate_connection_params(("host", 1)) is True
    assert stage.validate_connection_params(("host",)) is False
    assert "connect requires two connection parameters" in capsys.readouterr().out
