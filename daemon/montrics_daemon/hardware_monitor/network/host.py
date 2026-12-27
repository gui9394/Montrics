"""Vazão de rede via psutil. O mesmo algoritmo vale no Linux e no Windows."""

import logging
import time
from typing import Dict, List, Optional, Sequence, Tuple

import psutil

from ..base import TelemetryProvider
from .core import NetworkTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.network.host")


def _is_loopback(name: str) -> bool:
    lowered = name.lower()
    return lowered == "lo" or lowered.startswith("loopback")


def _visible_interfaces(names) -> List[str]:
    return sorted(name for name in names if not _is_loopback(name))


class PsutilNetworkProvider(TelemetryProvider):
    """Mede a vazão só das interfaces configuradas, em KB/s."""

    def __init__(self, interfaces: Optional[Sequence[str]] = None):
        super().__init__(NetworkTelemetry)
        self.interfaces: List[str] = list(
            dict.fromkeys(iface.strip() for iface in (interfaces or []) if iface and iface.strip())
        )
        self._prev_counters: Dict[str, Tuple[int, int]] = {}
        self._prev_time: Optional[float] = None
        self._warned_missing = False

        try:
            counters = psutil.net_io_counters(pernic=True) or {}
        except Exception:
            logger.error("Failed to inspect network interfaces during initialization.", exc_info=True)
            counters = {}

        if not self.interfaces:
            available = _visible_interfaces(counters.keys())
            logger.warning(
                "interfaces is not configured for net monitor in config.yml. "
                "Please specify interfaces (available: %s).",
                ", ".join(available) if available else "none",
            )
            return

        now = time.monotonic()
        for iface in self.interfaces:
            stats = counters.get(iface)
            if stats is not None:
                self._prev_counters[iface] = (int(stats.bytes_recv), int(stats.bytes_sent))
        self._prev_time = now

        if not self._prev_counters:
            available = _visible_interfaces(counters.keys())
            logger.warning(
                "None of the configured net interfaces (%s) were found at startup (available: %s).",
                ", ".join(self.interfaces),
                ", ".join(available) if available else "none",
            )
            self._warned_missing = True
        else:
            logger.info("Initialized PsutilNetworkProvider for interfaces: %s", self.interfaces)

    def read(self) -> NetworkTelemetry:
        if not self.interfaces:
            return NetworkTelemetry()

        try:
            counters = psutil.net_io_counters(pernic=True) or {}
        except Exception:
            logger.error("Failed to read network interface counters.", exc_info=True)
            return NetworkTelemetry()

        now = time.monotonic()
        if self._prev_time is None:
            for iface in self.interfaces:
                stats = counters.get(iface)
                if stats is not None:
                    self._prev_counters[iface] = (int(stats.bytes_recv), int(stats.bytes_sent))
            self._prev_time = now
            return NetworkTelemetry()

        dt = now - self._prev_time
        if dt <= 0.0:
            return NetworkTelemetry()

        delta_rx = 0
        delta_tx = 0
        any_present = False

        for iface in self.interfaces:
            stats = counters.get(iface)
            if stats is None:
                self._prev_counters.pop(iface, None)
                continue

            any_present = True
            curr_rx = int(stats.bytes_recv)
            curr_tx = int(stats.bytes_sent)

            prev = self._prev_counters.get(iface)
            if prev is not None:
                prev_rx, prev_tx = prev
                if curr_rx >= prev_rx:
                    delta_rx += curr_rx - prev_rx
                if curr_tx >= prev_tx:
                    delta_tx += curr_tx - prev_tx

            self._prev_counters[iface] = (curr_rx, curr_tx)

        self._prev_time = now

        if not any_present and not self._warned_missing:
            available = _visible_interfaces(counters.keys())
            logger.warning(
                "Configured net interfaces (%s) not found (available: %s).",
                ", ".join(self.interfaces),
                ", ".join(available) if available else "none",
            )
            self._warned_missing = True
        elif any_present:
            self._warned_missing = False

        return NetworkTelemetry(
            down=round(round(delta_rx / dt) / 1024),
            up=round(round(delta_tx / dt) / 1024),
        )
