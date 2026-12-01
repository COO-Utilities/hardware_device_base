"""Shared fixtures for the hardware device base class tests."""
import os
import sys
import uuid

import pytest

# Import the modules straight from src/ so the tests exercise the working tree,
# not whatever copy of the package happens to be installed in site-packages.
SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from hardware_device_base import HardwareDeviceBase  # noqa: E402


class DummyDevice(HardwareDeviceBase):
    """Minimal concrete device used to exercise the base class."""

    def connect(self, *args, **kwargs):
        if self.validate_connection_params(args):
            self._set_connected(True)

    def disconnect(self):
        self._set_connected(False)

    def _send_command(self, *args, **kwargs):
        return True

    def _read_reply(self):
        return None


@pytest.fixture
def device():
    """A device with logging disabled (prints to stdout instead)."""
    return DummyDevice(log=False)


@pytest.fixture
def logged_device(tmp_path):
    """A device with logging enabled, using a unique logger name per test."""
    logfile = str(tmp_path / f"test_{uuid.uuid4().hex}.log")
    dev = DummyDevice(log=True, logfile=logfile)
    yield dev
    for handler in list(dev.logger.handlers):
        handler.close()
        dev.logger.removeHandler(handler)
