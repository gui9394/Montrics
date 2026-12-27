"""Adaptação do daemon a Linux e Windows, com GPU NVIDIA (GTX) via NVML."""

import logging
import os
import sys
from types import SimpleNamespace

import pytest

from montrics_daemon.config.manager import CONFIG_PATH, resolve_config_path
from montrics_daemon.hardware_monitor import gpu as gpu_pkg
from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.cpu.core import CpuTelemetry, build_cpu_provider
from montrics_daemon.hardware_monitor.gpu.core import GpuTelemetry
from montrics_daemon.hardware_monitor.gpu import linux_amd
from montrics_daemon.hardware_monitor.gpu.factory import build_gpu_provider
from montrics_daemon.hardware_monitor.memory.core import MemoryTelemetry, build_memory_provider
from montrics_daemon.hardware_monitor.names import clean_hardware_name
from montrics_daemon.hardware_monitor.network.core import NetworkTelemetry, build_network_provider


def _cputime(user, system, idle):
    return SimpleNamespace(
        user=user,
        nice=0.0,
        system=system,
        idle=idle,
        iowait=0.0,
        irq=0.0,
        softirq=0.0,
        steal=0.0,
    )


class _NvmlMem:
    def __init__(self, used):
        self.used = used
        self.total = used
        self.free = 0


class FakeNvml:
    """Subconjunto do pynvml usado pelo provedor NVIDIA."""

    NVML_CLOCK_GRAPHICS = 0
    NVML_TEMPERATURE_GPU = 0

    def __init__(self, *, gpu=61, clock=1800, temp=67, used=3 * 1024**3, fail_init=False):
        self.gpu = gpu
        self.clock = clock
        self.temp = temp
        self.used = used
        self.fail_init = fail_init
        self.pci_ids = []
        self.indexes = []
        self.shutdowns = 0

    def nvmlInit(self):
        if self.fail_init:
            raise RuntimeError("driver missing")

    def nvmlShutdown(self):
        self.shutdowns += 1

    def nvmlDeviceGetHandleByIndex(self, index):
        self.indexes.append(index)
        return f"index:{index}"

    def nvmlDeviceGetHandleByPciBusId(self, pci_id):
        self.pci_ids.append(pci_id)
        return f"pci:{pci_id}"

    def nvmlDeviceGetUtilizationRates(self, handle):
        return SimpleNamespace(gpu=self.gpu, memory=10)

    def nvmlDeviceGetClockInfo(self, handle, clock_type):
        assert clock_type == self.NVML_CLOCK_GRAPHICS
        return self.clock

    def nvmlDeviceGetTemperature(self, handle, sensor):
        assert sensor == self.NVML_TEMPERATURE_GPU
        return self.temp

    def nvmlDeviceGetMemoryInfo(self, handle):
        return _NvmlMem(self.used)

    def nvmlDeviceGetName(self, handle):
        return getattr(self, "name", "")


def _patch_nvml(monkeypatch, fake):
    monkeypatch.setattr(
        "montrics_daemon.hardware_monitor.gpu.factory.load_nvml",
        lambda: fake,
        raising=False,
    )
    monkeypatch.setattr(
        "montrics_daemon.hardware_monitor.gpu.nvml.query_adapter_memory",
        lambda: [],
    )


def test_windows_config_path_uses_appdata():
    from montrics_daemon.config import manager as manager_mod

    resolve = getattr(manager_mod, "resolve_config_path", None)
    assert resolve is not None
    path = resolve(
        "win32",
        {"APPDATA": r"C:\Users\user\AppData\Roaming"},
        r"C:\Users\user",
    )
    assert path == os.path.join(r"C:\Users\user\AppData\Roaming", "Montrics", "config.yml")


def test_linux_config_path_uses_xdg_or_home_config():
    from montrics_daemon.config import manager as manager_mod

    resolve = manager_mod.resolve_config_path
    xdg = resolve("linux", {"XDG_CONFIG_HOME": "/tmp/cfg"}, "/home/user")
    home = resolve("linux", {}, "/home/user")
    assert xdg == os.path.join("/tmp/cfg", "Montrics", "config.yml")
    assert home == os.path.join("/home/user", ".config", "Montrics", "config.yml")


def test_montrics_config_overrides_platform_directory():
    from montrics_daemon.config import manager as manager_mod

    path = manager_mod.resolve_config_path(
        "win32",
        {"MONTRICS_CONFIG": r"D:\montrics\config.yml", "APPDATA": r"C:\ignored"},
        r"C:\Users\user",
    )
    assert path == r"D:\montrics\config.yml"


def test_imported_config_path_still_points_at_config_yml():
    assert CONFIG_PATH.endswith("config.yml")


def test_windows_memory_provider_reports_used_ram_and_swap(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "montrics_daemon.hardware_monitor.memory.host.psutil.virtual_memory",
            lambda: SimpleNamespace(used=8 * 1024**3),
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.memory.host.psutil.swap_memory",
            lambda: SimpleNamespace(used=512 * 1024**2),
            raising=False,
        )
        provider = build_memory_provider(monitor_id="ram")
        sample = provider.read()

    assert sample == MemoryTelemetry(use=8192, swap=512)


def test_windows_network_provider_sums_configured_nic_and_hides_loopback(monkeypatch, caplog):
    monkeypatch.setattr(sys, "platform", "win32")
    t0 = {
        "Loopback Pseudo-Interface 1": SimpleNamespace(bytes_recv=100, bytes_sent=100),
        "Ethernet": SimpleNamespace(bytes_recv=1000, bytes_sent=500),
    }
    t1 = {
        "Loopback Pseudo-Interface 1": SimpleNamespace(bytes_recv=999_999, bytes_sent=999_999),
        "Ethernet": SimpleNamespace(bytes_recv=1000 + 204_800, bytes_sent=500 + 51_200),
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "montrics_daemon.hardware_monitor.network.host.psutil.net_io_counters",
            lambda pernic=True: t0,
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.network.host.time.monotonic",
            lambda: 10.0,
            raising=False,
        )
        provider = build_network_provider(["Ethernet"], monitor_id="net")
        patch.setattr(
            "montrics_daemon.hardware_monitor.network.host.psutil.net_io_counters",
            lambda pernic=True: t1,
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.network.host.time.monotonic",
            lambda: 12.0,
            raising=False,
        )
        with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.network.host"):
            empty = build_network_provider([], monitor_id="net")
        sample = provider.read()

    assert sample == NetworkTelemetry(down=100, up=25)
    assert "Ethernet" in caplog.text
    assert "Loopback" not in caplog.text
    assert empty.read() == NetworkTelemetry()


def test_windows_cpu_provider_reads_use_and_clock_and_zero_temp(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    times = [_cputime(10, 0, 90), _cputime(60, 0, 140)]
    cursor = {"n": 0}

    def cpu_times(percpu=True):
        sample = times[min(cursor["n"], len(times) - 1)]
        cursor["n"] += 1
        return [sample]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.cpu_times",
            cpu_times,
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.cpu_freq",
            lambda percpu=False: SimpleNamespace(current=4100.0),
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.sensors_temperatures",
            lambda: {},
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.read_windows_cpu_celsius",
            lambda: 0,
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.read_cpu_name",
            lambda: "",
            raising=False,
        )
        provider = build_cpu_provider(socket_id=0, monitor_id="cpu")
        sample = provider.read()

    assert sample == CpuTelemetry(use=50, clock=4100, temp=0)


def test_windows_cpu_uses_thermal_zone_when_psutil_has_no_sensor(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.cpu_times",
            lambda percpu=True: [_cputime(1, 0, 1), _cputime(1, 0, 1)],
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.cpu_freq",
            lambda percpu=False: SimpleNamespace(current=2900.0),
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.psutil.sensors_temperatures",
            lambda: {},
            raising=False,
        )
        patch.setattr(
            "montrics_daemon.hardware_monitor.cpu.windows.read_windows_cpu_celsius",
            lambda: 46,
        )
        provider = build_cpu_provider(socket_id=0, monitor_id="cpu")
        sample = provider.read()

    assert sample.temp == 46


def test_missing_windows_cpu_sensor_warns_once(caplog, monkeypatch):
    import montrics_daemon.hardware_monitor.cpu.windows_thermal as thermal

    thermal._cache_until = 0
    thermal._warned = False
    thermal._acpi_checked = True
    thermal._acpi_rows = []
    monkeypatch.setattr(thermal, "query_thermal_kelvin", lambda: [])
    monkeypatch.setattr(thermal, "query_acpi_tenths", lambda: [])

    with caplog.at_level(logging.WARNING, logger=thermal.logger.name):
        assert thermal.read_windows_cpu_celsius() == 0
        assert thermal.read_windows_cpu_celsius() == 0

    assert caplog.text.count("sensor de CPU") == 1


def test_acpi_tenths_of_kelvin_convert_to_celsius():
    from montrics_daemon.hardware_monitor.cpu.windows_thermal import (
        celsius_from_acpi_tenths,
        celsius_from_kelvin,
        choose_cpu_celsius,
    )

    assert celsius_from_acpi_tenths(3200) == 47
    assert celsius_from_kelvin(320.0) == 47
    assert celsius_from_acpi_tenths(0) is None
    assert choose_cpu_celsius([("TZ01", 40), ("CPU Package", 61)]) == 61


def test_pdh_instance_ignores_the_computer_prefix():
    from montrics_daemon.hardware_monitor.win_pdh import counter_instance

    path = r"\\FELIPE\GPU Adapter Memory(luid_0x1_phys_0)\Shared Usage"
    assert counter_instance(path) == "luid_0x1_phys_0"


def test_shared_vram_uses_the_adapter_near_dedicated_usage():
    from montrics_daemon.hardware_monitor.gpu.wddm import shared_vram_mb

    samples = [(2_570_842_112, 157_671_424), (0, 8192)]
    assert shared_vram_mb(samples, 2_600_000_000) == round(157_671_424 / (1024**2))
    assert shared_vram_mb(samples, 3 * 1024**3) == 0
    assert shared_vram_mb([], 2_600_000_000) == 0


def test_nvml_read_includes_matching_shared_usage():
    from montrics_daemon.hardware_monitor.gpu.nvml import NvmlGpuProvider

    used = 2_600_000_000
    fake = FakeNvml(used=used)
    provider = NvmlGpuProvider(
        "nvml:0",
        nvml=fake,
        index=0,
        adapter_memory=lambda: [(2_570_842_112, 157_671_424), (0, 8192)],
    )
    sample = provider.read()
    provider.close()

    assert sample.vram_use == round(used / (1024**2))
    assert sample.vram_shared == round(157_671_424 / (1024**2))


def test_windows_cpu_other_socket_publishes_zeros(monkeypatch, caplog):
    monkeypatch.setattr(sys, "platform", "win32")
    with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.cpu.windows"):
        provider = build_cpu_provider(socket_id=1, monitor_id="cpu1")
        sample = provider.read()

    assert type(provider) is not TelemetryProvider
    assert sample == CpuTelemetry()
    assert "socket_id" in caplog.text


def test_windows_nvml_index_maps_gtx_telemetry(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    fake = FakeNvml()
    _patch_nvml(monkeypatch, fake)

    provider = build_gpu_provider(gpu_id="nvml:0", monitor_id="gpu")
    sample = provider.read()
    provider.close()

    assert sample == GpuTelemetry(use=61, clock=1800, temp=67, vram_use=3072, vram_shared=0)
    assert fake.indexes == [0]
    assert fake.shutdowns == 1


def _fake_linux_sysfs(monkeypatch, gpu_id: str, vendor: str) -> None:
    """O id PCI contém ':', que o NTFS recusa como nome de pasta."""

    def isdir(path):
        return str(path).replace("\\", "/").rstrip("/").endswith(gpu_id)

    def fake_open(path, *args, **kwargs):
        normalized = str(path).replace("\\", "/")
        assert normalized.endswith(f"{gpu_id}/vendor")
        from io import StringIO

        return StringIO(vendor + "\n")

    monkeypatch.setattr("montrics_daemon.hardware_monitor.gpu.factory.os.path.isdir", isdir)
    monkeypatch.setattr(
        "montrics_daemon.hardware_monitor.gpu.factory.open", fake_open, raising=False
    )


def test_linux_nvidia_vendor_uses_nvml_with_pci_id(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    _fake_linux_sysfs(monkeypatch, "0000:01:00.0", "0x10de")
    fake = FakeNvml(gpu=40, clock=1500, temp=55, used=2 * 1024**3)
    _patch_nvml(monkeypatch, fake)

    provider = build_gpu_provider(
        gpu_id="0000:01:00.0", sysfs_root=str(tmp_path), monitor_id="gpu"
    )
    sample = provider.read()

    assert sample == GpuTelemetry(use=40, clock=1500, temp=55, vram_use=2048, vram_shared=0)
    assert fake.pci_ids == ["0000:01:00.0"]


def test_linux_intel_vendor_stays_null(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(sys, "platform", "linux")
    _fake_linux_sysfs(monkeypatch, "0000:02:00.0", "0x8086")

    with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(
            gpu_id="0000:02:00.0", sysfs_root=str(tmp_path), monitor_id="gpu0"
        )

    assert type(provider) is TelemetryProvider
    assert provider.read() is None
    assert "0x8086" in caplog.text
    assert "provedor nulo" in caplog.text


def test_windows_pci_gpu_id_is_rejected(monkeypatch, caplog):
    monkeypatch.setattr(sys, "platform", "win32")
    with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(gpu_id="0000:01:00.0", monitor_id="gpu0")

    assert type(provider) is TelemetryProvider
    assert provider.read() is None
    message = caplog.text
    assert "gpu0" in message
    assert "0000:01:00.0" in message
    assert "nvml:" in message
    assert "provedor nulo" in message


def test_nvml_init_failure_degrades_to_null(monkeypatch, caplog):
    monkeypatch.setattr(sys, "platform", "win32")
    _patch_nvml(monkeypatch, FakeNvml(fail_init=True))

    with caplog.at_level(logging.WARNING, logger="montrics_daemon.hardware_monitor.gpu.factory"):
        provider = build_gpu_provider(gpu_id="NVML:1", monitor_id="gpu")

    assert type(provider) is TelemetryProvider
    assert provider.read() is None
    assert "NVML" in caplog.text
    assert "gpu" in caplog.text
    assert "provedor nulo" in caplog.text


def test_nvml_provider_is_exported_for_payload_contract():
    assert hasattr(gpu_pkg, "NvmlGpuProvider") or hasattr(
        __import__(
            "montrics_daemon.hardware_monitor.gpu.nvml",
            fromlist=["NvmlGpuProvider"],
        ),
        "NvmlGpuProvider",
    )


def _amd_device(tmp_path, **files):
    for name, value in files.items():
        (tmp_path / name).write_text(f"{value}\n", encoding="utf-8")
    return str(tmp_path)


def test_amd_name_comes_from_the_libdrm_table(tmp_path, monkeypatch):
    table = tmp_path / "amdgpu.ids"
    table.write_text("# comentário\n1.0.0\n73FF,\tC1,\tAMD Radeon RX 6600 XT\n", encoding="utf-8")
    monkeypatch.setattr(linux_amd, "AMDGPU_IDS_PATH", str(table))
    device = _amd_device(tmp_path, device="0x73ff", revision="0xc1")
    provider = linux_amd.AmdLinuxGpuProvider("0000:03:00.0", device_dir=device, hwmon_dir="")

    assert provider._get_name() == "AMD RX 6600 XT"


def test_amd_name_is_never_blank_for_a_detected_card(tmp_path, monkeypatch):
    monkeypatch.setattr(linux_amd, "AMDGPU_IDS_PATH", str(tmp_path / "ausente"))
    device = _amd_device(tmp_path, device="0x73ff", revision="0xc1")
    provider = linux_amd.AmdLinuxGpuProvider("0000:03:00.0", device_dir=device, hwmon_dir="")

    assert provider._get_name() == "AMD GPU"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("AMD Ryzen 7 5800X 8-Core Processor", "AMD Ryzen 7 5800X"),
        ("AMD Ryzen 5 5600G with Radeon Graphics", "AMD Ryzen 5 5600G"),
    ],
)
def test_cpu_name_drops_suffixes_that_overflow_the_label(raw, expected):
    assert clean_hardware_name(raw) == expected


def test_linux_keeps_the_existing_config_when_xdg_points_elsewhere(tmp_path):
    legacy = tmp_path / ".config" / "Montrics" / "config.yml"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("{}\n", encoding="utf-8")
    environ = {"XDG_CONFIG_HOME": str(tmp_path / "xdg")}

    assert resolve_config_path("linux", environ, str(tmp_path)) == str(legacy)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Intel(R) Core(TM) i5-10400F CPU @ 2.90GHz", "Intel Core i5-10400F"),
        ("12th Gen Intel(R) Core(TM) i7-12700K", "Intel Core i7-12700K"),
        ("NVIDIA GeForce RTX 3060", "NVIDIA RTX 3060"),
        ("NVIDIA GeForce RTX 4070 Ti SUPER", "RTX 4070 Ti SUPER"),
        ("AMD Radeon RX 6600 XT", "AMD RX 6600 XT"),
    ],
)
def test_names_fit_before_the_clock_column(raw, expected):
    assert clean_hardware_name(raw) == expected
