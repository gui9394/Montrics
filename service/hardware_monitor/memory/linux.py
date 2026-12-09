import logging
import psutil

from .core import BaseMemoryProvider, MemoryTelemetry

logger = logging.getLogger("hardware_monitor.memory.linux")


class LinuxMemoryProvider(BaseMemoryProvider):
    """
    Linux memory telemetry provider reading RAM and Swap usage via psutil.
    """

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

    def get_telemetry(self) -> MemoryTelemetry:
        return MemoryTelemetry(
            ram_bytes=self._get_ram_bytes(),
            ram_swap_bytes=self._get_ram_swap_bytes(),
        )
