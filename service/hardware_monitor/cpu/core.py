import sys
from dataclasses import dataclass

from ..base import NullTelemetryProvider, TelemetryProvider


@dataclass
class CpuTelemetry:
    """
    CPU telemetry in canonical payload units:
    - use: Percentage (0-100)
    - clock: Frequency in MHz
    - temp: Temperature in Celsius (°C)
    """

    use: int = 0
    clock: int = 0
    temp: int = 0


def build_cpu_provider(socket_id: int = 0) -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxCpuProvider

        return LinuxCpuProvider(socket_id=socket_id)
    return NullTelemetryProvider(CpuTelemetry)
