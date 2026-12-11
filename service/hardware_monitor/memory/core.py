import sys
from dataclasses import dataclass

from ..base import NullTelemetryProvider, TelemetryProvider


@dataclass
class MemoryTelemetry:
    """
    System RAM and Swap telemetry in canonical payload units (MB):
    - use: System memory used in MB
    - swap: System swap memory used in MB
    """

    use: int = 0
    swap: int = 0


def build_memory_provider() -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxMemoryProvider

        return LinuxMemoryProvider()
    return NullTelemetryProvider(MemoryTelemetry)
