import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from config.models import DaemonConfig

logger = logging.getLogger("hardware_monitor.net")


@dataclass
class NetworkTelemetry:
    """
    Network throughput telemetry returned by NetProvider.
    Values are provided in raw base units (bytes per second):
    - rx_bytes_per_sec: Download throughput in bytes/s
    - tx_bytes_per_sec: Upload throughput in bytes/s
    """

    rx_bytes_per_sec: int = 0
    tx_bytes_per_sec: int = 0


class BaseNetProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> NetworkTelemetry:
        pass


class NetMonitor:
    """
    Public network provider interface. Encapsulates platform-specific implementations.
    """

    def __init__(self, config: Optional[DaemonConfig] = None):
        self.config = config or DaemonConfig()
        self._delegate: Optional[BaseNetProvider] = None
        self._initialize_provider()

    def _initialize_provider(self):
        if sys.platform.startswith("linux"):
            try:
                from .linux import LinuxNetProvider

                self._delegate = LinuxNetProvider(self.config.net_interface)
            except Exception:
                logger.error("Failed to initialize LinuxNetProvider", exc_info=True)
        else:
            logger.warning(
                "No specific NetProvider implemented for platform '%s'", sys.platform
            )

    def get_telemetry(self) -> NetworkTelemetry:
        if self._delegate:
            return self._delegate.get_telemetry()
        return NetworkTelemetry()
