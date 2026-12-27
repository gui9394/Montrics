"""CPU no Windows via psutil. Temperatura vem de zona térmica, se o Windows expõe."""

import logging

import psutil

from ..base import TelemetryProvider
from ..names import read_cpu_name
from .core import CpuTelemetry
from .linux import _cpu_times_total_and_idle
from .windows_thermal import read_windows_cpu_celsius

logger = logging.getLogger("montrics_daemon.hardware_monitor.cpu.windows")


class WindowsCpuProvider(TelemetryProvider):
    """Uso e clock do pacote inteiro. ``socket_id`` diferente de 0 publica zeros."""

    def __init__(self, socket_id: int = 0):
        super().__init__(CpuTelemetry)
        self.socket_id = int(socket_id)
        self._prev = None
        self._name: str | None = None
        if self.socket_id != 0:
            logger.warning(
                "socket_id=%s sem topologia no Windows; publicando zeros.",
                self.socket_id,
            )
            return
        try:
            self._prev = psutil.cpu_times(percpu=True)
        except Exception:
            logger.debug("Could not initialize baseline CPU times", exc_info=True)

    def _get_cpu_use(self) -> int:
        try:
            current = psutil.cpu_times(percpu=True)
        except Exception:
            logger.error("Error reading CPU times from psutil", exc_info=True)
            return 0
        if not current:
            return 0
        prev = self._prev
        self._prev = current
        if not prev or len(prev) != len(current):
            return 0
        sum_total = 0.0
        sum_active = 0.0
        for prev_sample, curr_sample in zip(prev, current):
            t_prev, i_prev = _cpu_times_total_and_idle(prev_sample)
            t_curr, i_curr = _cpu_times_total_and_idle(curr_sample)
            dt_total = t_curr - t_prev
            dt_idle = i_curr - i_prev
            if dt_total > 0.0:
                sum_total += dt_total
                sum_active += max(0.0, dt_total - max(0.0, dt_idle))
        if sum_total <= 0.0:
            return 0
        pct = int(round((sum_active / sum_total) * 100.0))
        return max(0, min(100, pct))

    def _get_cpu_clock(self) -> int:
        try:
            per_cpu = psutil.cpu_freq(percpu=True)
            if per_cpu:
                vals = [
                    float(item.current)
                    for item in per_cpu
                    if item and getattr(item, "current", 0) and item.current > 0
                ]
                if vals:
                    return int(round(sum(vals) / len(vals)))
        except Exception:
            logger.debug("Could not read per-CPU frequency from psutil", exc_info=True)
        try:
            freq = psutil.cpu_freq()
            if freq and getattr(freq, "current", 0) and freq.current > 0:
                return int(round(freq.current))
        except Exception:
            logger.debug("Could not read CPU frequency from psutil", exc_info=True)
        return 0

    def _get_cpu_temp(self) -> int:
        try:
            temps = psutil.sensors_temperatures() or {}
        except Exception:
            temps = {}
        for entries in temps.values():
            for entry in entries or []:
                current = getattr(entry, "current", 0) or 0
                if current > 0:
                    return int(current)
        try:
            return int(read_windows_cpu_celsius())
        except Exception:
            logger.debug("Windows thermal zone unavailable", exc_info=True)
            return 0

    def _cpu_name(self) -> str:
        if self._name is None:
            self._name = read_cpu_name()
        return self._name

    def read(self) -> CpuTelemetry:
        if self.socket_id != 0:
            return CpuTelemetry()
        return CpuTelemetry(
            use=self._get_cpu_use(),
            clock=self._get_cpu_clock(),
            temp=self._get_cpu_temp(),
            name=self._cpu_name(),
        )
