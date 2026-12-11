import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional

from ..base import TelemetryProvider

logger = logging.getLogger("hardware_monitor.memory")


@dataclass
class MemoryTelemetry:
    """
    System RAM and Swap raw telemetry returned by MemoryProvider.
    Values are provided in raw base units (bytes):
    - ram_bytes: System memory used in bytes
    - ram_swap_bytes: System swap memory used in bytes
    """

    ram_bytes: int = 0
    ram_swap_bytes: int = 0


class BaseMemoryProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> MemoryTelemetry:
        pass


class MemoryMonitor(TelemetryProvider):
    """
    Public memory provider interface. Encapsulates platform-specific implementations
    and emits canonical MB integers (`use`, `swap`).
    """

    def __init__(self):
        self._delegate: Optional[BaseMemoryProvider] = None
        self._initialize_provider()

    def _initialize_provider(self):
        if sys.platform.startswith("linux"):
            try:
                from .linux import LinuxMemoryProvider

                self._delegate = LinuxMemoryProvider()
            except Exception:
                logger.error("Failed to initialize LinuxMemoryProvider", exc_info=True)
        else:
            logger.warning(
                "No specific MemoryProvider implemented for platform '%s'", sys.platform
            )

    def get_telemetry(self) -> MemoryTelemetry:
        if self._delegate:
            return self._delegate.get_telemetry()
        return MemoryTelemetry()

    def acquire(self) -> Optional[Dict[str, Any]]:
        tel = self.get_telemetry()
        return {
            "use": round(tel.ram_bytes / (1024**2)),
            "swap": round(tel.ram_swap_bytes / (1024**2)),
        }

    def zero_payload(self) -> Dict[str, Any]:
        return {"use": 0, "swap": 0}
