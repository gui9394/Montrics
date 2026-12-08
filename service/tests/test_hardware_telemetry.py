from types import SimpleNamespace
from unittest.mock import patch

from hardware_monitor.cpu.linux import LinuxCpuProvider
from hardware_monitor.gpu.linux_amd import AmdLinuxGpuDevice


def test_linux_cpu_provider_collects_ram_and_swap():
    with (
        patch("hardware_monitor.cpu.linux.psutil.cpu_percent", return_value=37),
        patch("hardware_monitor.cpu.linux.psutil.cpu_freq", return_value=SimpleNamespace(current=4150.0)),
        patch("hardware_monitor.cpu.linux.psutil.sensors_temperatures", return_value={}),
        patch("hardware_monitor.cpu.linux.psutil.virtual_memory", return_value=SimpleNamespace(used=8 * 1024**3)),
        patch("hardware_monitor.cpu.linux.psutil.swap_memory", return_value=SimpleNamespace(used=512 * 1024**2)),
    ):
        provider = LinuxCpuProvider()
        tel = provider.get_telemetry()

    assert tel.ram_bytes == 8 * 1024**3
    assert tel.ram_swap_bytes == 512 * 1024**2


def test_linux_cpu_provider_swap_fallback_returns_zero():
    with (
        patch("hardware_monitor.cpu.linux.psutil.cpu_percent", return_value=0),
        patch("hardware_monitor.cpu.linux.psutil.virtual_memory", return_value=SimpleNamespace(used=1024)),
        patch("hardware_monitor.cpu.linux.psutil.swap_memory", side_effect=RuntimeError("no swap")),
    ):
        provider = LinuxCpuProvider()
        assert provider._get_ram_swap_bytes() == 0


def test_amd_linux_gpu_separates_dedicated_vram_and_shared_gtt(tmp_path):
    dev_dir = tmp_path / "device"
    dev_dir.mkdir()
    (dev_dir / "gpu_busy_percent").write_text("64\n", encoding="utf-8")
    (dev_dir / "mem_info_vram_used").write_text(str(4 * 1024**3), encoding="utf-8")
    (dev_dir / "mem_info_gtt_used").write_text(str(1 * 1024**3), encoding="utf-8")

    gpu = AmdLinuxGpuDevice(
        card_name="card0",
        name="RX 6600 XT",
        pci_id="0000:03:00.0",
        device_dir=str(dev_dir),
        hwmon_dir=None,
    )
    tel = gpu.get_telemetry()

    assert tel.gpu_use == 64
    assert tel.vram_bytes == 4 * 1024**3
    assert tel.vram_shared_bytes == 1 * 1024**3
