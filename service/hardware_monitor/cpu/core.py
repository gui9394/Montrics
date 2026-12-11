import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional

from ..base import TelemetryProvider

logger = logging.getLogger("hardware_monitor.cpu")


@dataclass
class CpuTelemetry:
    """
    CPU raw telemetry returned by CpuProvider.
    Values are provided in raw base units:
    - cpu_use: Percentage (0-100)
    - cpu_clock: Frequency in MHz
    - cpu_temp: Temperature in Celsius (°C)
    """

    cpu_use: int = 0
    cpu_clock: int = 0
    cpu_temp: int = 0


class BaseCpuProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> CpuTelemetry:
        pass


class CpuMonitor(TelemetryProvider):
    """
    Public CPU provider interface. Encapsulates platform-specific implementations
    and emits canonical integers (`use`, `clock`, `temp`) for a physical socket.
    """

    def __init__(self, socket_id: int = 0):
        self.socket_id = int(socket_id)
        self._delegate: Optional[BaseCpuProvider] = None
        self._initialize_provider()

    def _initialize_provider(self):
        if sys.platform.startswith("linux"):
            try:
                from .linux import LinuxCpuProvider

                self._delegate = LinuxCpuProvider(socket_id=self.socket_id)
            except Exception:
                logger.error("Failed to initialize LinuxCpuProvider", exc_info=True)
        else:
            logger.warning(
                "No specific CpuProvider implemented for platform '%s'", sys.platform
            )

    def get_telemetry(self) -> CpuTelemetry:
        if self._delegate:
            return self._delegate.get_telemetry()
        return CpuTelemetry()

    def acquire(self) -> Optional[Dict[str, Any]]:
        tel = self.get_telemetry()
        return {
            "use": tel.cpu_use,
            "clock": int(tel.cpu_clock),
            "temp": int(tel.cpu_temp),
        }

    def zero_payload(self) -> Dict[str, Any]:
        return {"use": 0, "clock": 0, "temp": 0}
