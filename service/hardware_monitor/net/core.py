import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

from ..base import TelemetryProvider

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


class NetMonitor(TelemetryProvider):
    """
    Public network provider interface. Encapsulates platform-specific implementations
    and emits canonical KB/s integers (`down`, `up`).
    """

    def __init__(self, interfaces: Optional[Sequence[str]] = None):
        self.interfaces = list(interfaces or [])
        self._delegate: Optional[BaseNetProvider] = None
        self._initialize_provider()

    def _initialize_provider(self):
        if sys.platform.startswith("linux"):
            try:
                from .linux import LinuxNetProvider

                self._delegate = LinuxNetProvider(self.interfaces)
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

    def acquire(self) -> Optional[Dict[str, Any]]:
        tel = self.get_telemetry()
        return {
            "down": round(tel.rx_bytes_per_sec / 1024),
            "up": round(tel.tx_bytes_per_sec / 1024),
        }

    def zero_payload(self) -> Dict[str, Any]:
        return {"down": 0, "up": 0}
