import sys
from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.cpu.core import CpuTelemetry, build_cpu_provider
from montrics_daemon.hardware_monitor.cpu.linux import LinuxCpuProvider
from montrics_daemon.hardware_monitor.gpu.core import GpuTelemetry
from montrics_daemon.hardware_monitor.gpu.factory import build_gpu_provider
from montrics_daemon.hardware_monitor.gpu.linux_amd import AmdLinuxGpuProvider
from montrics_daemon.hardware_monitor.memory.core import MemoryTelemetry, build_memory_provider
from montrics_daemon.hardware_monitor.memory.host import PsutilMemoryProvider


def _cputime(user: float, system: float, idle: float, iowait: float = 0.0):
    return SimpleNamespace(
        user=user,
        nice=0.0,
        system=system,
        idle=idle,
        iowait=iowait,
        irq=0.0,
        softirq=0.0,
        steal=0.0,
    )


def test_linux_memory_provider_collects_ram_and_swap():
    with (
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.virtual_memory", return_value=SimpleNamespace(used=8 * 1024**3)),
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.swap_memory", return_value=SimpleNamespace(used=512 * 1024**2)),
    ):
        provider = PsutilMemoryProvider()
        tel = provider.read()

    assert tel.use == 8 * 1024
    assert tel.swap == 512


def test_memory_provider_collect_canonical_mb_and_payload():
    with (
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.virtual_memory", return_value=SimpleNamespace(used=8 * 1024**3)),
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.swap_memory", return_value=SimpleNamespace(used=512 * 1024**2)),
    ):
        provider = build_memory_provider()
        assert asdict(provider.read()) == {"use": 8192, "swap": 512}
        assert asdict(MemoryTelemetry()) == {"use": 0, "swap": 0}


def test_linux_memory_provider_swap_fallback_returns_zero():
    with (
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.virtual_memory", return_value=SimpleNamespace(used=1024)),
        patch("montrics_daemon.hardware_monitor.memory.host.psutil.swap_memory", side_effect=RuntimeError("no swap")),
    ):
        provider = PsutilMemoryProvider()
        assert provider._get_ram_swap_bytes() == 0


def test_linux_cpu_provider_isolates_multi_socket_telemetry(tmp_path):
    # Socket 0 -> cpu0, cpu1; Socket 1 -> cpu2, cpu3
    for idx, pkg in [(0, 0), (1, 0), (2, 1), (3, 1)]:
        topo = tmp_path / f"cpu{idx}" / "topology"
        topo.mkdir(parents=True)
        (topo / "physical_package_id").write_text(f"{pkg}\n", encoding="utf-8")

    t0 = [_cputime(10, 0, 90), _cputime(10, 0, 90), _cputime(10, 0, 90), _cputime(10, 0, 90)]
    # Socket 0: +50 active / +100 total = 50% ; Socket 1: +20 active / +100 total = 20%
    t1 = [_cputime(60, 0, 140), _cputime(60, 0, 140), _cputime(30, 0, 170), _cputime(30, 0, 170)]

    freqs = [
        SimpleNamespace(current=4000.0),
        SimpleNamespace(current=4200.0),
        SimpleNamespace(current=3000.0),
        SimpleNamespace(current=3200.0),
    ]
    temps = {
        "coretemp": [
            SimpleNamespace(label="Package id 0", current=63.0),
            SimpleNamespace(label="Package id 1", current=54.0),
        ]
    }

    with (
        patch("montrics_daemon.hardware_monitor.cpu.linux.psutil.cpu_times", side_effect=[t0, t0, t1, t1]),
        patch("montrics_daemon.hardware_monitor.cpu.linux.psutil.cpu_freq", return_value=freqs),
        patch(
            "montrics_daemon.hardware_monitor.cpu.linux.psutil.sensors_temperatures",
            return_value=temps,
            create=True,
        ),
    ):
        sock0 = LinuxCpuProvider(socket_id=0, cpu_sysfs_root=str(tmp_path))
        sock1 = LinuxCpuProvider(socket_id=1, cpu_sysfs_root=str(tmp_path))

        tel0 = sock0.read()
        tel1 = sock1.read()

    assert tel0.use == 50
    assert tel0.clock == 4100
    assert tel0.temp == 63

    assert tel1.use == 20
    assert tel1.clock == 3100
    assert tel1.temp == 54


def test_cpu_provider_payload():
    with patch("montrics_daemon.hardware_monitor.cpu.linux.psutil.cpu_times", return_value=[_cputime(0, 0, 100)]):
        provider = build_cpu_provider(socket_id=0)
        assert provider.schema() == {"use": 0, "clock": 0, "temp": 0, "name": ""}
        assert asdict(CpuTelemetry()) == {"use": 0, "clock": 0, "temp": 0, "name": ""}


def test_amd_linux_gpu_separates_dedicated_vram_and_shared_gtt(tmp_path):
    dev_dir = tmp_path / "device"
    dev_dir.mkdir()
    (dev_dir / "gpu_busy_percent").write_text("64\n", encoding="utf-8")
    (dev_dir / "mem_info_vram_used").write_text(str(4 * 1024**3), encoding="utf-8")
    (dev_dir / "mem_info_gtt_used").write_text(str(1 * 1024**3), encoding="utf-8")

    gpu = AmdLinuxGpuProvider(
        gpu_id="0000:03:00.0",
        device_dir=str(dev_dir),
        hwmon_dir=None,
    )
    tel = gpu.read()

    assert tel.use == 64
    assert tel.vram_use == 4 * 1024
    assert tel.vram_shared == 1 * 1024


def test_gpu_provider_collect_and_payload(tmp_path):
    dev_dir = tmp_path / "device"
    dev_dir.mkdir()
    (dev_dir / "gpu_busy_percent").write_text("80\n", encoding="utf-8")
    (dev_dir / "mem_info_vram_used").write_text(str(4 * 1024**3), encoding="utf-8")
    (dev_dir / "mem_info_gtt_used").write_text(str(1 * 1024**3), encoding="utf-8")

    provider = AmdLinuxGpuProvider(
        gpu_id="0000:03:00.0",
        device_dir=str(dev_dir),
        hwmon_dir=None,
    )
    assert asdict(provider.read()) == {
        "use": 80,
        "clock": 0,
        "temp": 0,
        "vram_use": 4096,
        "vram_shared": 1024,
        "name": "AMD GPU",
    }
    assert provider.schema() == {
        "use": 0,
        "clock": 0,
        "temp": 0,
        "vram_use": 0,
        "vram_shared": 0,
        "name": "",
    }


def _make_gpu_sysfs(tmp_path, vendor="0x1002"):
    dev_dir = tmp_path / "0000:03:00.0"
    try:
        dev_dir.mkdir()
    except OSError:
        pytest.skip("filesystem does not allow ':' in directory names")
    (dev_dir / "vendor").write_text(f"{vendor}\n", encoding="utf-8")
    (dev_dir / "gpu_busy_percent").write_text("42\n", encoding="utf-8")
    (dev_dir / "mem_info_vram_used").write_text(str(2 * 1024**3), encoding="utf-8")
    (dev_dir / "mem_info_gtt_used").write_text(str(512 * 1024**2), encoding="utf-8")
    return dev_dir


def test_build_gpu_provider_amd_collects_values(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    _make_gpu_sysfs(tmp_path)

    provider = build_gpu_provider("0000:03:00.0", sysfs_root=str(tmp_path))
    tel = provider.read()

    assert tel.use == 42
    assert tel.vram_use == 2 * 1024
    assert tel.vram_shared == 512


def test_build_gpu_provider_unsupported_vendor_returns_null_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    _make_gpu_sysfs(tmp_path, vendor="0x8086")

    provider = build_gpu_provider("0000:03:00.0", sysfs_root=str(tmp_path))

    assert type(provider) is TelemetryProvider
    assert provider.schema() == asdict(GpuTelemetry())
    assert provider.read() is None


def test_build_gpu_provider_empty_id_returns_null_provider():
    provider = build_gpu_provider("")

    assert type(provider) is TelemetryProvider
    assert provider.schema() == asdict(GpuTelemetry())
    assert provider.read() is None


def test_build_gpu_provider_invalid_id_returns_null_provider(tmp_path):
    provider = build_gpu_provider("invalid", sysfs_root=str(tmp_path))

    assert type(provider) is TelemetryProvider
    assert provider.schema() == asdict(GpuTelemetry())
    assert provider.read() is None
