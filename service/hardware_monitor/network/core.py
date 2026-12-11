import sys
from dataclasses import dataclass
from typing import Optional, Sequence

from ..base import NullTelemetryProvider, TelemetryProvider


@dataclass
class NetworkTelemetry:
    """
    Network throughput telemetry returned by LinuxNetworkProvider.
    Values are provided in KB/s:
    - down: Download throughput in KB/s
    - up: Upload throughput in KB/s
    """

    down: int = 0
    up: int = 0


def build_network_provider(
    interfaces: Optional[Sequence[str]] = None,
) -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxNetworkProvider

        return LinuxNetworkProvider(interfaces)
    return NullTelemetryProvider(NetworkTelemetry)
