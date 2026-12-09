import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from hardware_monitor.cpu.core import CpuMonitor
from hardware_monitor.cpu.linux import LinuxCpuProvider
from hardware_monitor.gpu.core import GpuMonitor
from hardware_monitor.gpu.linux_amd import AmdLinuxGpuDevice, AmdLinuxGpuDeviceFinder
from hardware_monitor.memory.core import MemoryMonitor
from hardware_monitor.memory.linux import LinuxMemoryProvider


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
        patch("hardware_monitor.memory.linux.psutil.virtual_memory", return_value=SimpleNamespace(used=8 * 1024**3)),
        patch("hardware_monitor.memory.linux.psutil.swap_memory", return_value=SimpleNamespace(used=512 * 1024**2)),
    ):
        provider = LinuxMemoryProvider()
        tel = provider.get_telemetry()

    assert tel.ram_bytes == 8 * 1024**3
    assert tel.ram_swap_bytes == 512 * 1024**2


def test_memory_monitor_collect_canonical_mb_and_zero_payload():
    with (
        patch("hardware_monitor.memory.linux.psutil.virtual_memory", return_value=SimpleNamespace(used=8 * 1024**3)),
        patch("hardware_monitor.memory.linux.psutil.swap_memory", return_value=SimpleNamespace(used=512 * 1024**2)),
    ):
        mon = MemoryMonitor()
        assert mon.collect() == {"use": 8192, "swap": 512}
        assert mon.zero_payload() == {"use": 0, "swap": 0}


def test_linux_memory_provider_swap_fallback_returns_zero():
    with (
        patch("hardware_monitor.memory.linux.psutil.virtual_memory", return_value=SimpleNamespace(used=1024)),
        patch("hardware_monitor.memory.linux.psutil.swap_memory", side_effect=RuntimeError("no swap")),
    ):
        provider = LinuxMemoryProvider()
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
        patch("hardware_monitor.cpu.linux.psutil.cpu_times", side_effect=[t0, t0, t1, t1]),
        patch("hardware_monitor.cpu.linux.psutil.cpu_freq", return_value=freqs),
        patch("hardware_monitor.cpu.linux.psutil.sensors_temperatures", return_value=temps),
    ):
        sock0 = LinuxCpuProvider(socket_id=0, cpu_sysfs_root=str(tmp_path))
        sock1 = LinuxCpuProvider(socket_id=1, cpu_sysfs_root=str(tmp_path))

        tel0 = sock0.get_telemetry()
        tel1 = sock1.get_telemetry()

    assert tel0.cpu_use == 50
    assert tel0.cpu_clock == 4100
    assert tel0.cpu_temp == 63

    assert tel1.cpu_use == 20
    assert tel1.cpu_clock == 3100
    assert tel1.cpu_temp == 54


def test_cpu_monitor_zero_payload():
    with patch("hardware_monitor.cpu.linux.psutil.cpu_times", return_value=[_cputime(0, 0, 100)]):
        mon = CpuMonitor(socket_id=0)
        assert mon.zero_payload() == {"use": 0, "clock": 0, "temp": 0}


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


def test_gpu_monitor_collect_and_zero_payload(tmp_path):
    dev_dir = tmp_path / "device"
    dev_dir.mkdir()
    (dev_dir / "gpu_busy_percent").write_text("80\n", encoding="utf-8")
    (dev_dir / "mem_info_vram_used").write_text(str(4 * 1024**3), encoding="utf-8")
    (dev_dir / "mem_info_gtt_used").write_text(str(1 * 1024**3), encoding="utf-8")

    gpu = AmdLinuxGpuDevice(
        card_name="card0",
        name="RX 6600 XT",
        pci_id="0000:03:00.0",
        device_dir=str(dev_dir),
        hwmon_dir=None,
    )
    with patch("hardware_monitor.gpu.linux_amd.AmdLinuxGpuDeviceFinder.find_gpus", return_value=[gpu]):
        mon = GpuMonitor(gpu_id="0000:03:00.0")
        assert mon.collect() == {
            "use": 80,
            "clock": 0,
            "temp": 0,
            "vram_use": 4096,
            "vram_shared": 1024,
        }
        assert mon.zero_payload() == {
            "use": 0,
            "clock": 0,
            "temp": 0,
            "vram_use": 0,
            "vram_shared": 0,
        }


def test_amd_gpu_finder_lspci_uses_timeout_and_falls_back(tmp_path):
    finder = AmdLinuxGpuDeviceFinder()
    with patch(
        "subprocess.check_output",
        side_effect=subprocess.TimeoutExpired(cmd="lspci", timeout=2.0),
    ) as mock_run:
        name = finder._get_gpu_friendly_name(str(tmp_path), "0000:03:00.0")

    assert mock_run.call_args.kwargs.get("timeout") == 2.0
    assert name == "AMD GPU (0000:03:00.0)"
