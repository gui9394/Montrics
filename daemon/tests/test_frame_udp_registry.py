import logging
import os
import sys
from dataclasses import asdict

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from montrics_daemon.config.models import (
    SUPPORTED_MONITOR_TYPES,
    DaemonConfig,
    default_monitors,
    validate_monitors_map,
)
from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.frame.core import FrameTelemetry
from montrics_daemon.hardware_monitor.frame.frame_udp import FrameUdpProvider
from montrics_daemon.hardware_monitor.hardware_monitor import ComponentRegistry, HardwareMonitor

ZERO_FRAME = asdict(FrameTelemetry())


def build(monitor_id, cfg):
    return ComponentRegistry().create_component(monitor_id, cfg, DaemonConfig().hardware)


def assert_listening(component):
    assert component.policy.acquire_pause == 0.0
    assert component.policy.expiry_timeout == 2.0
    assert component.policy.log_expiry is False


# --- monitor válido / defaults ---------------------------------------------


def test_valid_frame_udp_monitor_uses_listening_frame_udp_provider():
    component = build(
        "frame",
        {
            "type": "frame_udp",
            "port": 19871,
            "pid": 1234,
            "window_ms": 5000,
            "fps_window_ms": 500,
            "sample_interval_ms": 100,
        },
    )

    assert_listening(component)
    assert isinstance(component.provider, FrameUdpProvider)
    assert component.provider.port == 19871
    assert component.provider.pid == 1234
    assert component.provider.window_ms == 5000
    assert component.provider.fps_window_ms == 500
    assert component.provider.sample_interval_ms == 100
    assert component.get_telemetry() == ZERO_FRAME


def test_frame_udp_defaults_when_optional_params_absent():
    component = build("frame", {"type": "frame_udp"})

    provider = component.provider
    assert isinstance(provider, FrameUdpProvider)
    assert provider.port == 9881
    assert provider.pid is None
    assert provider.window_ms == 10_000
    assert provider.fps_window_ms == 1_000
    assert provider.sample_interval_ms == 500


def test_config_preserves_frame_udp_params():
    cfg = DaemonConfig.from_dict(
        {
            "monitors": {
                "frame": {
                    "type": "frame_udp",
                    "port": 9881,
                    "window_ms": 10000,
                    "fps_window_ms": 1000,
                }
            }
        }
    )

    assert cfg.monitors["frame"] == {
        "type": "frame_udp",
        "port": 9881,
        "window_ms": 10000,
        "fps_window_ms": 1000,
    }


# --- parâmetros inválidos → ERROR + provedor nulo ---------------------------


@pytest.mark.parametrize(
    "extra,param_name",
    [
        ({"port": 0}, "port"),
        ({"port": 65536}, "port"),
        ({"port": -1}, "port"),
        ({"port": "9881"}, "port"),
        ({"port": 9881.0}, "port"),
        ({"port": True}, "port"),
        ({"pid": 0}, "pid"),
        ({"pid": -3}, "pid"),
        ({"pid": 1.5}, "pid"),
        ({"pid": "1234"}, "pid"),
        ({"pid": True}, "pid"),
        ({"window_ms": 0}, "window_ms"),
        ({"window_ms": -1}, "window_ms"),
        ({"window_ms": "10000"}, "window_ms"),
        ({"window_ms": 10000.0}, "window_ms"),
        ({"fps_window_ms": 0}, "fps_window_ms"),
        ({"fps_window_ms": -100}, "fps_window_ms"),
        ({"fps_window_ms": 20000}, "fps_window_ms"),
        ({"window_ms": 1000, "fps_window_ms": 1001}, "fps_window_ms"),
        ({"sample_interval_ms": 0}, "sample_interval_ms"),
        ({"sample_interval_ms": -5}, "sample_interval_ms"),
        ({"sample_interval_ms": "500"}, "sample_interval_ms"),
        ({"sample_interval_ms": True}, "sample_interval_ms"),
    ],
)
def test_invalid_frame_udp_params_fall_back_to_null_provider(extra, param_name, caplog):
    cfg = {"type": "frame_udp", **extra}
    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor"):
        component = build("frame", cfg)

    assert_listening(component)
    assert type(component.provider) is TelemetryProvider
    assert not isinstance(component.provider, FrameUdpProvider)
    assert component.provider.schema() == ZERO_FRAME
    assert component.get_snapshot() == (ZERO_FRAME, False)
    assert any(
        record.levelno == logging.ERROR
        and "'frame'" in record.getMessage()
        and param_name in record.getMessage()
        for record in caplog.records
    )


def test_invalid_range_loads_config_but_builds_null_provider(caplog):
    # A faixa é validada no builder, não no carregamento da configuração.
    cfg = DaemonConfig.from_dict(
        {"monitors": {"frame": {"type": "frame_udp", "port": 0, "window_ms": -1}}}
    )
    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor"):
        monitor = HardwareMonitor(cfg)

    component = monitor.components["frame"]
    assert type(component.provider) is TelemetryProvider
    assert component.get_telemetry() == ZERO_FRAME
    assert any(record.levelno == logging.ERROR for record in caplog.records)


# --- dois monitores em portas distintas -------------------------------------


def test_two_frame_udp_monitors_on_distinct_ports():
    cfg = DaemonConfig.from_dict(
        {
            "monitors": {
                "frame_a": {"type": "frame_udp", "port": 19872, "sample_interval_ms": 10},
                "frame_b": {"type": "frame_udp", "port": 19873, "sample_interval_ms": 10},
            }
        }
    )

    monitor = HardwareMonitor(cfg)
    provider_a = monitor.components["frame_a"].provider
    provider_b = monitor.components["frame_b"].provider

    assert isinstance(provider_a, FrameUdpProvider)
    assert isinstance(provider_b, FrameUdpProvider)
    assert provider_a is not provider_b
    assert provider_a.port == 19872
    assert provider_b.port == 19873
    assert_listening(monitor.components["frame_a"])
    assert_listening(monitor.components["frame_b"])
    assert monitor.get_telemetry() == {
        "frame_a": ZERO_FRAME,
        "frame_b": ZERO_FRAME,
    }


# --- default frame_udp / ausência e rejeição de vulkan_frame ----------------


def test_default_monitors_declare_frame_udp_only():
    defaults = default_monitors()

    assert defaults["frame"] == {"type": "frame_udp", "port": 9881}
    assert "vulkan_frame" not in SUPPORTED_MONITOR_TYPES
    assert "frame_udp" in SUPPORTED_MONITOR_TYPES


def test_unknown_similar_type_still_rejected():
    with pytest.raises(ValueError, match="unsupported type"):
        validate_monitors_map({"frame": {"type": "frame_udp_v2"}})


def test_vulkan_frame_rejected_by_validate_monitors_map():
    with pytest.raises(ValueError, match=r"unsupported type 'vulkan_frame'"):
        validate_monitors_map({"frame": {"type": "vulkan_frame"}})


def test_vulkan_frame_rejected_by_create_component():
    with pytest.raises(ValueError, match=r"Unsupported monitor type 'vulkan_frame'"):
        build("frame", {"type": "vulkan_frame"})


def test_hardware_monitor_with_default_config_uses_frame_udp_provider():
    monitor = HardwareMonitor(DaemonConfig())

    provider = monitor.components["frame"].provider
    assert isinstance(provider, FrameUdpProvider)
    assert provider.port == 9881
