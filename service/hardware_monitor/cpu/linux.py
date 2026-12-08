import glob
import logging
import os
import psutil
from typing import Optional

from .core import BaseCpuProvider, CpuTelemetry

logger = logging.getLogger("hardware_monitor.cpu.linux")

# Known internal CPU thermal sensor drivers
CPU_SENSOR_DRIVERS = (
    "coretemp",          # Intel x86
    "k10temp",           # AMD x86
    "zenpower",          # AMD x86 (alternative kernel module)
    "cpu-thermal",       # ARM / Embedded
    "cpu_thermal",       # ARM / Embedded
    "bcm2835_thermal",   # Raspberry Pi ARM
    "soc_thermal",       # ARM SoC
)


def _read_sysfs_int(path: str) -> Optional[int]:
    """Helper to safely read an integer from a sysfs file."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            content = f.read().strip()
            return int(content)
    except Exception:
        return None


class LinuxCpuProvider(BaseCpuProvider):
    """
    Linux CPU telemetry provider. Reads internal CPU thermal sensors (Intel/AMD/ARM),
    CPU usage, frequency, and RAM usage via psutil and sysfs fallbacks.
    """

    def __init__(self):
        try:
            psutil.cpu_percent(interval=None)
            logger.info("Initialized LinuxCpuProvider using psutil and sysfs.")
        except Exception:
            logger.error("Error initializing psutil CPU percent", exc_info=True)

    def _get_cpu_temp(self) -> int:
        # 1. Try psutil.sensors_temperatures() matching internal CPU sensor drivers
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                # First pass: look specifically for known CPU thermal drivers
                for driver, entries in temps.items():
                    driver_lower = driver.lower()
                    if driver_lower in CPU_SENSOR_DRIVERS:
                        if not entries:
                            continue

                        # 1a. Highest priority: CPU package / Tctl / Tdie
                        for entry in entries:
                            label_lower = (entry.label or "").lower()
                            if any(k in label_lower for k in ("package id", "tctl", "tdie", "tccd1")):
                                if entry.current > 0:
                                    return int(entry.current)

                        # 1b. Secondary priority: Core 0 / Edge
                        for entry in entries:
                            label_lower = (entry.label or "").lower()
                            if any(k in label_lower for k in ("core 0", "edge")):
                                if entry.current > 0:
                                    return int(entry.current)

                        # 1c. Fallback: first valid non-zero entry in this CPU driver
                        for entry in entries:
                            if entry.current > 0:
                                return int(entry.current)


                # Second pass: check for generic thermal zones with 'cpu' in driver name
                for driver, entries in temps.items():
                    if "cpu" in driver.lower() or "thermal" in driver.lower():
                        for entry in entries:
                            if entry.current > 0:
                                return int(entry.current)
        except Exception:
            logger.debug("Error reading temperatures from psutil", exc_info=True)

        # 2. Fallback: direct sysfs scan of /sys/class/thermal/thermal_zone*
        try:
            for zone_type_path in sorted(glob.glob("/sys/class/thermal/thermal_zone*/type")):
                zone_dir = os.path.dirname(zone_type_path)
                try:
                    with open(zone_type_path, "r") as f:
                        zone_type = f.read().strip().lower()
                except Exception:
                    continue

                if any(kw in zone_type for kw in ("cpu", "soc", "x86_pkg_temp", "bcm2835")):
                    temp_raw = _read_sysfs_int(os.path.join(zone_dir, "temp"))
                    if temp_raw is not None and temp_raw > 0:
                        # sysfs thermal_zone temp is in millidegrees Celsius
                        temp_c = temp_raw // 1000 if temp_raw > 1000 else temp_raw
                        if 0 < temp_c < 150:
                            return temp_c
        except Exception:
            logger.debug("Error reading thermal_zone from sysfs", exc_info=True)

        return 0

    def _get_cpu_clock(self) -> int:
        # 1. Try psutil.cpu_freq()
        try:
            cpu_freqs = psutil.cpu_freq()
            if cpu_freqs and cpu_freqs.current > 0:
                return int(cpu_freqs.current)
        except Exception:
            logger.debug("Could not read CPU frequency from psutil", exc_info=True)

        # 2. Fallback: sysfs /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq (kHz)
        scaling_cur = _read_sysfs_int("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
        if scaling_cur is not None and scaling_cur > 0:
            return scaling_cur // 1000

        # 3. Fallback: /proc/cpuinfo "cpu MHz"
        try:
            if os.path.exists("/proc/cpuinfo"):
                with open("/proc/cpuinfo", "r") as f:
                    for line in f:
                        if "cpu mhz" in line.lower():
                            parts = line.split(":")
                            if len(parts) == 2:
                                return int(float(parts[1].strip()))
        except Exception:
            logger.debug("Could not read CPU frequency from /proc/cpuinfo", exc_info=True)

        return 0

    def _get_cpu_use(self) -> int:
        try:
            return int(psutil.cpu_percent(interval=None))
        except Exception:
            logger.error("Error reading CPU percent from psutil", exc_info=True)
            return 0

    def _get_ram_bytes(self) -> int:
        try:
            ram_info = psutil.virtual_memory()
            return ram_info.used
        except Exception:
            logger.error("Error reading virtual memory from psutil", exc_info=True)
            return 0

    def _get_ram_swap_bytes(self) -> int:
        try:
            swap_info = psutil.swap_memory()
            return swap_info.used
        except Exception:
            logger.error("Error reading swap memory from psutil", exc_info=True)
            return 0

    def get_telemetry(self) -> CpuTelemetry:
        return CpuTelemetry(
            cpu_use=self._get_cpu_use(),
            cpu_clock=self._get_cpu_clock(),
            cpu_temp=self._get_cpu_temp(),
            ram_bytes=self._get_ram_bytes(),
            ram_swap_bytes=self._get_ram_swap_bytes(),
        )


