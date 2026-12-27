import glob
import logging
import os
import re
from typing import Any, Dict, List, Optional

import psutil

from ..base import TelemetryProvider
from .core import CpuTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.cpu.linux")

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

_CPU_DIR_RE = re.compile(r"^cpu(\d+)$")


def _read_sysfs_int(path: str) -> Optional[int]:
    """Helper to safely read an integer from a sysfs file."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            return int(f.read().strip())
    except Exception:
        return None


def discover_socket_cpus(
    socket_id: int,
    cpu_sysfs_root: str = "/sys/devices/system/cpu",
) -> Optional[List[int]]:
    """
    Descobre os índices de CPU lógica pertencentes ao `physical_package_id` informado.
    Retorna `None` quando não houver arquivos de topologia disponíveis (fallback global para socket 0),
    ou uma lista de índices (possivelmente vazia se o socket não existir).
    """
    topology_found = False
    matching: List[int] = []

    for topo_path in sorted(glob.glob(os.path.join(cpu_sysfs_root, "cpu*", "topology", "physical_package_id"))):
        cpu_dir = os.path.basename(os.path.dirname(os.path.dirname(topo_path)))
        match = _CPU_DIR_RE.match(cpu_dir)
        if not match:
            continue
        pkg_id = _read_sysfs_int(topo_path)
        if pkg_id is None:
            continue
        topology_found = True
        if pkg_id == socket_id:
            matching.append(int(match.group(1)))

    if not topology_found:
        return None if socket_id == 0 else []
    return sorted(matching)


def _cpu_times_total_and_idle(sample: Any) -> tuple[float, float]:
    """Extrai (total, idle) a partir de uma tupla de tempos CPU do psutil."""
    idle = float(getattr(sample, "idle", 0.0)) + float(getattr(sample, "iowait", 0.0))
    total = 0.0
    for field_name in ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal"):
        total += float(getattr(sample, field_name, 0.0))
    return total, idle


class LinuxCpuProvider(TelemetryProvider):
    """
    Linux CPU telemetry provider isolated per physical socket (`socket_id`).
    Uses stateless `psutil.cpu_times(percpu=True)` deltas and Linux sysfs topology
    so concurrent socket instances never share mutable global state.
    """


    def __init__(
        self,
        socket_id: int = 0,
        cpu_sysfs_root: str = "/sys/devices/system/cpu",
    ):
        super().__init__(CpuTelemetry)
        self.socket_id = int(socket_id)
        self.cpu_sysfs_root = cpu_sysfs_root
        self._cpu_indices: Optional[List[int]] = discover_socket_cpus(
            self.socket_id, cpu_sysfs_root=self.cpu_sysfs_root
        )
        self._prev_times: Optional[Dict[int, Any]] = None

        if self._cpu_indices is not None and not self._cpu_indices:
            logger.warning("No logical CPUs found for socket_id=%d", self.socket_id)
        else:
            try:
                self._snapshot_prev_times()
            except Exception:
                logger.debug("Could not initialize baseline CPU times", exc_info=True)
            logger.info(
                "Initialized LinuxCpuProvider (socket_id=%d, cpus=%s).",
                self.socket_id,
                self._cpu_indices if self._cpu_indices is not None else "all",
            )

    def _target_indices(self, percpu_len: int) -> List[int]:
        if self._cpu_indices is None:
            return list(range(percpu_len))
        return [idx for idx in self._cpu_indices if 0 <= idx < percpu_len]

    def _snapshot_prev_times(self) -> None:
        all_times = psutil.cpu_times(percpu=True)
        if not all_times:
            return
        indices = self._target_indices(len(all_times))
        self._prev_times = {idx: all_times[idx] for idx in indices}

    def _get_cpu_use(self) -> int:
        if self._cpu_indices is not None and not self._cpu_indices:
            return 0
        try:
            all_times = psutil.cpu_times(percpu=True)
            if not all_times:
                return 0
            indices = self._target_indices(len(all_times))
            if not indices:
                return 0

            curr_map = {idx: all_times[idx] for idx in indices}
            if self._prev_times is None:
                self._prev_times = curr_map
                return 0

            sum_total = 0.0
            sum_active = 0.0
            for idx in indices:
                prev = self._prev_times.get(idx)
                curr = curr_map[idx]
                if prev is None:
                    continue
                t_prev, i_prev = _cpu_times_total_and_idle(prev)
                t_curr, i_curr = _cpu_times_total_and_idle(curr)
                dt_total = t_curr - t_prev
                dt_idle = i_curr - i_prev
                if dt_total > 0.0:
                    sum_total += dt_total
                    sum_active += max(0.0, dt_total - max(0.0, dt_idle))

            self._prev_times = curr_map
            if sum_total <= 0.0:
                return 0
            pct = int(round((sum_active / sum_total) * 100.0))
            return max(0, min(100, pct))
        except Exception:
            logger.error("Error reading CPU times from psutil", exc_info=True)
            return 0

    def _get_cpu_clock(self) -> int:
        if self._cpu_indices is not None and not self._cpu_indices:
            return 0

        # 1. Try per-CPU frequencies from psutil
        try:
            freqs = psutil.cpu_freq(percpu=True)
            if freqs:
                indices = self._target_indices(len(freqs))
                vals = [float(freqs[idx].current) for idx in indices if freqs[idx] and freqs[idx].current > 0]
                if vals:
                    return int(round(sum(vals) / len(vals)))
        except Exception:
            logger.debug("Could not read per-CPU frequency from psutil", exc_info=True)

        # 2. Fallback: sysfs scaling_cur_freq (kHz) across CPUs of this socket
        if self._cpu_indices is not None:
            vals_mhz: List[int] = []
            for idx in self._cpu_indices:
                khz = _read_sysfs_int(
                    os.path.join(self.cpu_sysfs_root, f"cpu{idx}", "cpufreq", "scaling_cur_freq")
                )
                if khz is not None and khz > 0:
                    vals_mhz.append(khz // 1000)
            if vals_mhz:
                return sum(vals_mhz) // len(vals_mhz)
        else:
            try:
                cpu_freqs = psutil.cpu_freq()
                if cpu_freqs and cpu_freqs.current > 0:
                    return int(cpu_freqs.current)
            except Exception:
                pass
            scaling_cur = _read_sysfs_int(
                os.path.join(self.cpu_sysfs_root, "cpu0", "cpufreq", "scaling_cur_freq")
            )
            if scaling_cur is not None and scaling_cur > 0:
                return scaling_cur // 1000

        # 3. Fallback: /proc/cpuinfo "cpu MHz" (apenas socket 0 ou único)
        if self.socket_id == 0:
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

    def _get_cpu_temp(self) -> int:
        if self._cpu_indices is not None and not self._cpu_indices:
            return 0

        package_label = f"package id {self.socket_id}"

        # 1. Try psutil.sensors_temperatures() matching internal CPU sensor drivers
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                # First pass: exact socket package match (e.g. Intel coretemp "Package id 0/1")
                for driver, entries in temps.items():
                    if driver.lower() in CPU_SENSOR_DRIVERS and entries:
                        for entry in entries:
                            label_lower = (entry.label or "").lower()
                            if package_label in label_lower and entry.current > 0:
                                return int(entry.current)

                # Second pass: generic CPU package/die labels (single-socket or AMD k10temp/zenpower)
                for driver, entries in temps.items():
                    if driver.lower() in CPU_SENSOR_DRIVERS and entries:
                        for entry in entries:
                            label_lower = (entry.label or "").lower()
                            if any(k in label_lower for k in ("package id", "tctl", "tdie", "tccd1")):
                                if "package id" in label_lower and package_label not in label_lower:
                                    continue
                                if entry.current > 0:
                                    return int(entry.current)

                        if self.socket_id == 0:
                            for entry in entries:
                                label_lower = (entry.label or "").lower()
                                if any(k in label_lower for k in ("core 0", "edge")) and entry.current > 0:
                                    return int(entry.current)
                            for entry in entries:
                                if entry.current > 0:
                                    return int(entry.current)

                # Third pass: generic thermal zones with 'cpu' in driver name (socket 0 fallback)
                if self.socket_id == 0:
                    for driver, entries in temps.items():
                        if "cpu" in driver.lower() or "thermal" in driver.lower():
                            for entry in entries:
                                if entry.current > 0:
                                    return int(entry.current)
        except Exception:
            logger.debug("Error reading temperatures from psutil", exc_info=True)

        # 2. Fallback: direct sysfs scan of /sys/class/thermal/thermal_zone*
        if self.socket_id == 0:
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
                            temp_c = temp_raw // 1000 if temp_raw > 1000 else temp_raw
                            if 0 < temp_c < 150:
                                return temp_c
            except Exception:
                logger.debug("Error reading thermal_zone from sysfs", exc_info=True)

        return 0

    def read(self) -> CpuTelemetry:
        from ..names import read_cpu_name

        return CpuTelemetry(
            use=self._get_cpu_use(),
            clock=int(self._get_cpu_clock()),
            temp=int(self._get_cpu_temp()),
            name=read_cpu_name(),
        )
