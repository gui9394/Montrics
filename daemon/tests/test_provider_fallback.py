import logging
import sys

import pytest

from montrics_daemon.config.models import DaemonConfig
from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.cpu.core import CpuTelemetry, build_cpu_provider
from montrics_daemon.hardware_monitor.gpu.core import GpuTelemetry
from montrics_daemon.hardware_monitor.gpu.factory import build_gpu_provider
from montrics_daemon.hardware_monitor.hardware_monitor import ComponentRegistry, HardwareMonitor
from montrics_daemon.hardware_monitor.memory.core import MemoryTelemetry, build_memory_provider
from montrics_daemon.hardware_monitor.network.core import NetworkTelemetry, build_network_provider


def _assert_null_provider(provider, telemetry_type):
    assert type(provider) is TelemetryProvider
    assert provider.read() is None
    assert provider.schema() == vars(telemetry_type())


def _records(caplog, level, logger_name):
    return [
        record
        for record in caplog.records
        if record.levelno == level and record.name == logger_name
    ]


@pytest.mark.parametrize(
    "build, telemetry_type, logger_name",
    [
        (lambda mid: build_cpu_provider(monitor_id=mid), CpuTelemetry, "montrics_daemon.hardware_monitor.cpu.core"),
        (lambda mid: build_memory_provider(monitor_id=mid), MemoryTelemetry, "montrics_daemon.hardware_monitor.memory.core"),
        (
            lambda mid: build_network_provider(monitor_id=mid),
            NetworkTelemetry,
            "montrics_daemon.hardware_monitor.network.core",
        ),
        (
            lambda mid: build_gpu_provider(gpu_id="0000:01:00.0", monitor_id=mid),
            GpuTelemetry,
            "montrics_daemon.hardware_monitor.gpu.factory",
        ),
    ],
)
def test_non_linux_returns_null_provider_with_warning(build, telemetry_type, logger_name, monkeypatch, caplog):
    monkeypatch.setattr(sys, "platform", "darwin")

    with caplog.at_level(logging.WARNING, logger=logger_name):
        provider = build("monitor-x")

    _assert_null_provider(provider, telemetry_type)
    warnings = _records(caplog, logging.WARNING, logger_name)
    assert len(warnings) == 1
    message = warnings[0].getMessage()
    assert "monitor-x" in message
    assert "darwin" in message
    assert "sem implementação" in message
    assert "provedor nulo" in message


def test_gpu_empty_id_returns_null_provider_with_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(gpu_id="", monitor_id="gpu0")

    _assert_null_provider(provider, GpuTelemetry)
    warnings = _records(caplog, logging.WARNING, "montrics_daemon.hardware_monitor.gpu.factory")
    assert len(warnings) == 1
    assert "gpu_id vazio" in warnings[0].getMessage()


def test_gpu_malformed_id_returns_null_provider_with_error(caplog):
    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(gpu_id="not-a-pci-id", monitor_id="gpu0")

    _assert_null_provider(provider, GpuTelemetry)
    errors = _records(caplog, logging.ERROR, "montrics_daemon.hardware_monitor.gpu.factory")
    assert len(errors) == 1
    message = errors[0].getMessage()
    assert "gpu0" in message
    assert "not-a-pci-id" in message
    assert "provedor nulo" in message


def test_gpu_missing_pci_device_returns_null_provider_with_error(tmp_path, caplog, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(
            gpu_id="0000:01:00.0", sysfs_root=str(tmp_path), monitor_id="gpu0"
        )

    _assert_null_provider(provider, GpuTelemetry)
    errors = _records(caplog, logging.ERROR, "montrics_daemon.hardware_monitor.gpu.factory")
    assert len(errors) == 1
    message = errors[0].getMessage()
    assert "gpu0" in message
    assert "0000:01:00.0" in message
    assert str(tmp_path / "0000:01:00.0") in message
    assert "provedor nulo" in message


def test_gpu_unsupported_vendor_returns_null_provider_with_warning(tmp_path, caplog, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    from io import StringIO

    monkeypatch.setattr(
        "montrics_daemon.hardware_monitor.gpu.factory.os.path.isdir",
        lambda path: str(path).replace("\\", "/").rstrip("/").endswith("0000:01:00.0"),
    )
    monkeypatch.setattr(
        "montrics_daemon.hardware_monitor.gpu.factory.open",
        lambda *args, **kwargs: StringIO("0x8086\n"),
        raising=False,
    )

    with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(
            gpu_id="0000:01:00.0", sysfs_root=str(tmp_path), monitor_id="gpu0"
        )

    _assert_null_provider(provider, GpuTelemetry)
    warnings = _records(caplog, logging.WARNING, "montrics_daemon.hardware_monitor.gpu.factory")
    assert len(warnings) == 1
    message = warnings[0].getMessage()
    assert "0x8086" in message
    assert "0000:01:00.0" in message
    assert "provedor nulo" in message


def test_unexpected_build_failure_logs_error_and_propagates(caplog):
    stopped = []

    class _FakeComponent:
        def stop(self):
            stopped.append(True)

    def _ok_builder(monitor_id, cfg, hw):
        return _FakeComponent()

    def _boom_builder(monitor_id, cfg, hw):
        raise RuntimeError("boom")

    registry = ComponentRegistry(builders={"ok": _ok_builder, "boom": _boom_builder})
    cfg = DaemonConfig(monitors={"good": {"type": "ok"}, "bad": {"type": "boom"}})

    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor"):
        with pytest.raises(RuntimeError, match="boom"):
            HardwareMonitor(cfg, registry=registry)

    assert stopped == [True]
    errors = _records(caplog, logging.ERROR, "montrics_daemon.hardware_monitor")
    assert len(errors) == 1
    assert "Falha inesperada ao construir monitor 'bad'" in errors[0].getMessage()
    assert errors[0].exc_info is not None
    assert errors[0].exc_info[0] is RuntimeError
