from dataclasses import asdict

import pytest

from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.component_monitor import ComponentMonitor
from montrics_daemon.hardware_monitor.cpu.core import CpuTelemetry
from montrics_daemon.hardware_monitor.cpu.linux import LinuxCpuProvider
from montrics_daemon.hardware_monitor.frame.core import FrameTelemetry
from montrics_daemon.hardware_monitor.frame.frame_udp import FrameUdpProvider
from montrics_daemon.hardware_monitor.gpu.core import GpuTelemetry
from montrics_daemon.hardware_monitor.gpu.linux_amd import AmdLinuxGpuProvider
from montrics_daemon.hardware_monitor.memory.core import MemoryTelemetry
from montrics_daemon.hardware_monitor.memory.host import PsutilMemoryProvider
from montrics_daemon.hardware_monitor.network.core import NetworkTelemetry
from montrics_daemon.hardware_monitor.network.host import PsutilNetworkProvider



def _make_provider(provider_cls, tmp_path):
    if provider_cls is AmdLinuxGpuProvider:
        return provider_cls("0000:03:00.0", device_dir=str(tmp_path), hwmon_dir=None)
    if provider_cls is FrameUdpProvider:
        return provider_cls(port=0)
    return provider_cls()



def _zero_payload(telemetry_type):
    slot = ComponentMonitor.polling(
        "probe", TelemetryProvider(telemetry_type), poll_interval=0.01, stale_timeout=0.05
    )
    return slot.get_telemetry()


ZERO_CASES = [
    (CpuTelemetry, {"use": 0, "clock": 0, "temp": 0, "name": ""}),
    (MemoryTelemetry, {"use": 0, "swap": 0}),
    (
        GpuTelemetry,
        {"use": 0, "clock": 0, "temp": 0, "vram_use": 0, "vram_shared": 0, "name": ""},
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
            "name": "",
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
    payload = TelemetryProvider(telemetry_type).schema()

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
        (PsutilMemoryProvider, MemoryTelemetry),
        (AmdLinuxGpuProvider, GpuTelemetry),
        (PsutilNetworkProvider, NetworkTelemetry),
        (FrameUdpProvider, FrameTelemetry),
    ],
)
def test_public_providers_declare_canonical_telemetry_type(
    provider_cls, telemetry_type, tmp_path
):
    provider = _make_provider(provider_cls, tmp_path)
    assert provider._telemetry_type is telemetry_type
    assert provider.schema() == asdict(telemetry_type())


@pytest.mark.parametrize(
    "provider_cls",
    [
        LinuxCpuProvider,
        PsutilMemoryProvider,
        AmdLinuxGpuProvider,
        PsutilNetworkProvider,
        FrameUdpProvider,
    ],
)
def test_concrete_providers_override_read(provider_cls, tmp_path):
    provider = _make_provider(provider_cls, tmp_path)
    assert type(provider).read is not TelemetryProvider.read


def test_telemetry_type_must_be_dataclass():
    with pytest.raises(TypeError, match="must be a dataclass"):
        TelemetryProvider(dict)
