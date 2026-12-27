"""RAM e swap via psutil. O mesmo algoritmo vale no Linux e no Windows."""

import logging

import psutil

from ..base import TelemetryProvider
from .core import MemoryTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.memory.host")


class PsutilMemoryProvider(TelemetryProvider):
    """Lê RAM e swap em uso com ``psutil`` e publica megabytes."""

    def __init__(self) -> None:
        super().__init__(MemoryTelemetry)

    def _get_ram_bytes(self) -> int:
        try:
            return int(psutil.virtual_memory().used)
        except Exception:
            logger.error("Error reading virtual memory from psutil", exc_info=True)
            return 0

    def _get_ram_swap_bytes(self) -> int:
        try:
            return int(psutil.swap_memory().used)
        except Exception:
            logger.error("Error reading swap memory from psutil", exc_info=True)
            return 0

    def read(self) -> MemoryTelemetry:
        return MemoryTelemetry(
            use=round(self._get_ram_bytes() / (1024**2)),
            swap=round(self._get_ram_swap_bytes() / (1024**2)),
        )
