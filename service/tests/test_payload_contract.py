from dataclasses import asdict

import pytest

from hardware_monitor.base import NullTelemetryProvider, TelemetryProvider
from hardware_monitor.component_monitor import ComponentMonitor
from hardware_monitor.cpu.core import CpuTelemetry
from hardware_monitor.cpu.linux import LinuxCpuProvider
from hardware_monitor.frame.core import FrameTelemetry
from hardware_monitor.frame.vulkan_layer import VulkanFrameProvider
from hardware_monitor.gpu.core import GpuTelemetry
from hardware_monitor.gpu.linux_amd import AmdLinuxGpuDevice
from hardware_monitor.memory.core import MemoryTelemetry
from hardware_monitor.memory.linux import LinuxMemoryProvider
from hardware_monitor.network.core import NetworkTelemetry
from hardware_monitor.network.linux import LinuxNetworkProvider


class _ZeroProvider(TelemetryProvider):
    def __init__(self, telemetry_type):
        self.telemetry_type = telemetry_type

    def acquire(self):
        return None


def _zero_payload(telemetry_type):
    slot = ComponentMonitor.polling(
        "probe", _ZeroProvider(telemetry_type), poll_interval=0.01, stale_timeout=0.05
    )
    return slot.get_telemetry()


ZERO_CASES = [
    (CpuTelemetry, {"use": 0, "clock": 0, "temp": 0}),
    (MemoryTelemetry, {"use": 0, "swap": 0}),
    (
        GpuTelemetry,
        {"use": 0, "clock": 0, "temp": 0, "vram_use": 0, "vram_shared": 0},
    ),
    (NetworkTelemetry, {"down": 0, "up": 0}),
    (
        FrameTelemetry,
        {
            "fps_app": 0,
            "fps_app_min": 0,
            "ft_app": 0.0,
            "fps_out": 0,
            "fps_out_min": 0,
            "ft_out": 0.0,
            "fg_active": False,
        },
    ),
]

SAMPLE_CASES = [
    (
        GpuTelemetry(
            use=64,
            clock=2100,
            temp=70,
            vram_use=4096,
            vram_shared=1024,
        ),
        {
            "use": 64,
            "clock": 2100,
            "temp": 70,
            "vram_use": 4096,
            "vram_shared": 1024,
        },
    ),
    (
        FrameTelemetry(
            fps_app=60,
            fps_app_min=50,
            ft_app=16.67,
            fps_out=120,
            fps_out_min=100,
            ft_out=8.33,
            fg_active=True,
        ),
        {
            "fps_app": 60,
            "fps_app_min": 50,
            "ft_app": 16.67,
            "fps_out": 120,
            "fps_out_min": 100,
            "ft_out": 8.33,
            "fg_active": True,
        },
    ),
]


@pytest.mark.parametrize(("telemetry_type", "expected"), ZERO_CASES)
def test_zero_payload_matches_canonical_schema(telemetry_type, expected):
    payload = _zero_payload(telemetry_type)

    assert payload == expected
    for key, value in expected.items():
        assert type(payload[key]) is type(value)


@pytest.mark.parametrize(("telemetry_type", "expected"), ZERO_CASES)
def test_null_provider_returns_canonical_zero(telemetry_type, expected):
    payload = asdict(NullTelemetryProvider(telemetry_type).acquire())

    assert payload == expected
    assert set(payload) == set(_zero_payload(telemetry_type))
    for key, value in expected.items():
        assert type(payload[key]) is type(value)


@pytest.mark.parametrize(("sample", "expected"), SAMPLE_CASES)
def test_sample_payload_keeps_zero_schema_keys_and_types(sample, expected):
    payload = asdict(sample)

    assert payload == expected
    assert set(payload) == set(_zero_payload(type(sample)))
    for key, value in expected.items():
        assert type(payload[key]) is type(value)


@pytest.mark.parametrize(
    ("provider_cls", "telemetry_type"),
    [
        (LinuxCpuProvider, CpuTelemetry),
        (LinuxMemoryProvider, MemoryTelemetry),
        (AmdLinuxGpuDevice, GpuTelemetry),
        (LinuxNetworkProvider, NetworkTelemetry),
        (VulkanFrameProvider, FrameTelemetry),
    ],
)
def test_public_providers_declare_canonical_telemetry_type(
    provider_cls, telemetry_type
):
    assert provider_cls.telemetry_type is telemetry_type


def test_telemetry_type_must_be_dataclass():
    with pytest.raises(TypeError, match="must be a dataclass"):

        class _InvalidProvider(TelemetryProvider):
            telemetry_type = dict

            def acquire(self):
                return None
