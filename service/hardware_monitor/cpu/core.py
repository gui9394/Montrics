import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("hardware_monitor.cpu")


@dataclass
class CpuTelemetry:
    """
    CPU and System RAM raw telemetry returned by CpuProvider.
    Values are provided in raw base units:
    - cpu_use: Percentage (0-100)
    - cpu_clock: Frequency in MHz
    - cpu_temp: Temperature in Celsius (°C)
    - ram_bytes: System memory used in bytes
    - ram_swap_bytes: System swap memory used in bytes
    """

    cpu_use: int = 0
    cpu_clock: int = 0
    cpu_temp: int = 0
    ram_bytes: int = 0
    ram_swap_bytes: int = 0


class BaseCpuProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> CpuTelemetry:
        pass


class CpuMonitor:
    """
    Public CPU provider interface. Encapsulates platform-specific implementations.
    """

    def __init__(self):
        self._delegate: Optional[BaseCpuProvider] = None
        self._initialize_provider()

    def _initialize_provider(self):
        if sys.platform.startswith("linux"):
            try:
                from .linux import LinuxCpuProvider

                self._delegate = LinuxCpuProvider()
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

