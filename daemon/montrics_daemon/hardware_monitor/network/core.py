import logging
import sys
from dataclasses import dataclass
from typing import Optional, Sequence

from ..base import TelemetryProvider

logger = logging.getLogger("montrics_daemon.hardware_monitor.network.core")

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
    monitor_id: str = "",
) -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxNetworkProvider

        return LinuxNetworkProvider(interfaces)
    logger.warning(
        "Monitor '%s' sem implementação para a plataforma %s; usando provedor nulo.",
        monitor_id,
        sys.platform,
    )
    return TelemetryProvider(NetworkTelemetry)
