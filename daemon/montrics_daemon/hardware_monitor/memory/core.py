import logging
import sys
from dataclasses import dataclass

from ..base import TelemetryProvider

logger = logging.getLogger("montrics_daemon.hardware_monitor.memory.core")

@dataclass
class MemoryTelemetry:
    """
    System RAM and Swap telemetry in canonical payload units (MB):
    - use: System memory used in MB
    - swap: System swap memory used in MB
    """

    use: int = 0
    swap: int = 0


def build_memory_provider(monitor_id: str = "") -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxMemoryProvider

        return LinuxMemoryProvider()
    logger.warning(
        "Monitor '%s' sem implementação para a plataforma %s; usando provedor nulo.",
        monitor_id,
        sys.platform,
    )
    return TelemetryProvider(MemoryTelemetry)
