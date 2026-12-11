import logging
import psutil

from ..base import TelemetryProvider
from .core import MemoryTelemetry

logger = logging.getLogger("hardware_monitor.memory.linux")


class LinuxMemoryProvider(TelemetryProvider):
    """
    Linux memory telemetry provider reading RAM and Swap usage via psutil.
    """

    telemetry_type = MemoryTelemetry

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

    def acquire(self) -> MemoryTelemetry:
        return MemoryTelemetry(
            use=round(self._get_ram_bytes() / (1024**2)),
            swap=round(self._get_ram_swap_bytes() / (1024**2)),
        )
