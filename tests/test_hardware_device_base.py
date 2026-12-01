"""Unit tests for HardwareDeviceBase."""
import logging

import pytest

from hardware_device_base import HardwareDeviceBase
from conftest import DummyDevice


# --- construction -----------------------------------------------------------

def test_cannot_instantiate_abstract_base():
    with pytest.raises(TypeError):
        HardwareDeviceBase(log=False)  # pylint: disable=abstract-class-instantiated


def test_missing_abstract_method_prevents_instantiation():
    class Incomplete(HardwareDeviceBase):
        def connect(self, *args, **kwargs):
            pass

        def disconnect(self):
            pass

        def _send_command(self, *args, **kwargs):
            return True
        # _read_reply intentionally missing

    with pytest.raises(TypeError):
        Incomplete(log=False)  # pylint: disable=abstract-class-instantiated


def test_default_state(device):
    assert device.connected is False
    assert device.initialized is False
    assert device.status == 0
    assert device.status_string == ""
    assert device.verbose is False
    assert device.get_status() == (0, "")
    assert device.lock is not None


def test_log_false_disables_logger(device):
    assert device.logger is None


def test_log_true_creates_logger(logged_device):
    assert isinstance(logged_device.logger, logging.Logger)
    assert logged_device.logger.level == logging.INFO


def test_log_true_adds_console_and_file_handlers(logged_device):
    # pytest configures the root logger, so this also checks that handlers are
    # added even when an ancestor logger already has handlers
    handler_types = {type(h) for h in logged_device.logger.handlers}
    assert logging.FileHandler in handler_types
    assert logging.StreamHandler in handler_types


def test_log_file_is_written(tmp_path):
    logfile = tmp_path / "written_device.log"
    dev = DummyDevice(log=True, logfile=str(logfile))
    try:
        dev.report_error("written to file")
        for handler in dev.logger.handlers:
            handler.flush()
        assert logfile.exists()
        assert "written to file" in logfile.read_text()
    finally:
        for handler in list(dev.logger.handlers):
            handler.close()
            dev.logger.removeHandler(handler)


def test_log_file_name_gets_log_extension(tmp_path):
    base = tmp_path / "no_extension"
    dev = DummyDevice(log=True, logfile=str(base))
    try:
        files = [h.baseFilename for h in dev.logger.handlers
                 if isinstance(h, logging.FileHandler)]
        assert files == [str(base) + ".log"]
    finally:
        for handler in list(dev.logger.handlers):
            handler.close()
            dev.logger.removeHandler(handler)


def test_second_device_with_same_logfile_does_not_duplicate_handlers(tmp_path):
    logfile = str(tmp_path / "shared.log")
    first = DummyDevice(log=True, logfile=logfile)
    second = DummyDevice(log=True, logfile=logfile)
    try:
        assert first.logger is second.logger
        assert len(second.logger.handlers) == 2
    finally:
        for handler in list(first.logger.handlers):
            handler.close()
            first.logger.removeHandler(handler)


# --- report_* without a logger ---------------------------------------------

def test_report_error_without_logger(device, capsys):
    device.report_error("boom", errno=5)
    assert capsys.readouterr().out.strip() == "ERROR (5): boom"
    assert device.get_status() == (5, "boom")


def test_report_error_default_errno(device, capsys):
    device.report_error("boom")
    assert "ERROR (-1): boom" in capsys.readouterr().out
    assert device.get_status() == (-1, "boom")


def test_report_info_without_logger(device, capsys):
    device.report_info("hello")
    assert capsys.readouterr().out.strip() == "INFO (0): hello"
    assert device.get_status() == (0, "hello")


def test_report_warning_without_logger(device, capsys):
    device.report_warning("careful", errno=2)
    assert capsys.readouterr().out.strip() == "WARNING (2): careful"
    assert device.get_status() == (2, "careful")


def test_report_debug_silent_unless_verbose(device, capsys):
    device.report_debug("hidden")
    assert capsys.readouterr().out == ""

    device.set_verbose(True)
    capsys.readouterr()  # discard the "Verbose mode" message
    device.report_debug("shown")
    assert capsys.readouterr().out.strip() == "shown"


def test_report_debug_does_not_change_status(device):
    device.set_verbose(True)
    device.report_debug("debug only")
    assert device.get_status() == (0, "")


def test_set_verbose_without_logger(device, capsys):
    device.set_verbose(True)
    assert device.verbose is True
    assert "Verbose mode: True" in capsys.readouterr().out
    device.set_verbose(False)
    assert device.verbose is False


# --- report_* with a logger -------------------------------------------------

@pytest.mark.parametrize(
    "method, level",
    [
        ("report_error", logging.ERROR),
        ("report_warning", logging.WARNING),
        ("report_info", logging.INFO),
    ],
)
def test_report_methods_with_logger(logged_device, caplog, method, level):
    with caplog.at_level(logging.DEBUG, logger=logged_device.logger.name):
        getattr(logged_device, method)("a message", 7)
    records = [r for r in caplog.records if r.name == logged_device.logger.name]
    assert len(records) == 1
    assert records[0].levelno == level
    assert records[0].getMessage() == "a message"
    assert logged_device.get_status() == (7, "a message")


def test_set_verbose_with_logger_changes_level(logged_device):
    logged_device.set_verbose(True)
    assert logged_device.logger.level == logging.DEBUG
    logged_device.set_verbose(False)
    assert logged_device.logger.level == logging.INFO


def test_report_debug_with_logger(logged_device, caplog):
    logged_device.set_verbose(True)
    with caplog.at_level(logging.DEBUG, logger=logged_device.logger.name):
        logged_device.report_debug("dbg")
    assert any(r.levelno == logging.DEBUG and r.getMessage() == "dbg"
               for r in caplog.records)


# --- connection / initialization state -------------------------------------

def test_set_connected_and_is_connected(device):
    device._set_connected(True)  # pylint: disable=protected-access
    assert device.is_connected() is True
    device._set_connected(False)  # pylint: disable=protected-access
    assert device.is_connected() is False


def test_connect_and_disconnect_via_subclass(device):
    device.connect("localhost", 1234)
    assert device.is_connected()
    device.disconnect()
    assert not device.is_connected()


def test_initialize(device):
    assert device.is_initialized() is False
    assert device.initialize() is True
    assert device.is_initialized() is True


# --- validate_connection_params --------------------------------------------

def test_validate_connection_params_valid(device):
    assert device.validate_connection_params(("localhost", 1234)) is True


def test_validate_connection_params_extra_params_ok(device):
    assert device.validate_connection_params(("localhost", 1234, "extra")) is True


@pytest.mark.parametrize(
    "params, expected_msg",
    [
        (("localhost",), "connect requires two connection parameters"),
        ((), "connect requires two connection parameters"),
        ((1234, 1234), "First argument must be a string."),
        (("localhost", "1234"), "Second argument must be an integer."),
        (("localhost", 12.5), "Second argument must be an integer."),
    ],
)
def test_validate_connection_params_invalid_without_logger(
        device, capsys, params, expected_msg):
    assert device.validate_connection_params(params) is False
    assert expected_msg in capsys.readouterr().out
    status, status_string = device.get_status()
    assert status == -1
    assert expected_msg in status_string


def test_validate_connection_params_no_args(device, capsys):
    assert device.validate_connection_params() is False
    assert "must be passed as a tuple or list" in capsys.readouterr().out
    assert device.get_status()[0] == -1


@pytest.mark.parametrize("bad_arg", [1234, "localhost", None])
def test_validate_connection_params_not_a_sequence(device, capsys, bad_arg):
    assert device.validate_connection_params(bad_arg) is False
    assert "must be passed as a tuple or list" in capsys.readouterr().out


def test_validate_connection_params_accepts_list(device):
    assert device.validate_connection_params(["localhost", 1234]) is True


def test_connect_with_no_args_does_not_crash(device):
    device.connect()
    assert not device.is_connected()


def test_validate_connection_params_invalid_with_logger(logged_device, caplog):
    with caplog.at_level(logging.ERROR, logger=logged_device.logger.name):
        assert logged_device.validate_connection_params(("localhost",)) is False
    assert any("connect requires two connection parameters" in r.getMessage()
               for r in caplog.records)


def test_failed_connect_leaves_device_disconnected(device):
    device.connect("localhost")
    assert not device.is_connected()


# --- _set_status ------------------------------------------------------------

def test_set_status_valid(device):
    device._set_status((3, "ok"))  # pylint: disable=protected-access
    assert device.get_status() == (3, "ok")


@pytest.mark.parametrize("bad_status", [("3", "ok"), (3, 4), (None, None)])
def test_set_status_invalid_without_logger(device, capsys, bad_status):
    device._set_status((1, "previous"))  # pylint: disable=protected-access
    device._set_status(bad_status)  # pylint: disable=protected-access
    assert "Status must be a tuple of form (int, string)." in capsys.readouterr().out
    assert device.get_status() == (1, "previous")


def test_set_status_invalid_with_logger(logged_device, caplog):
    with caplog.at_level(logging.ERROR, logger=logged_device.logger.name):
        logged_device._set_status(("x", "y"))  # pylint: disable=protected-access
    assert any("Status must be a tuple" in r.getMessage() for r in caplog.records)
    assert logged_device.get_status() == (0, "")


def test_dummy_device_is_a_hardware_device():
    assert issubclass(DummyDevice, HardwareDeviceBase)
