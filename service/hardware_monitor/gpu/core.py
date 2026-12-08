import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from config.models import DaemonConfig

logger = logging.getLogger("hardware_monitor.gpu")


@dataclass
class GpuTelemetry:
    """
    GPU and VRAM raw telemetry returned by GpuDevice.
    Values are provided in raw base units:
    - gpu_use: Percentage (0-100)
    - gpu_clock: Frequency in MHz
    - gpu_temp: Temperature in Celsius (°C)
    - vram_bytes: Dedicated video memory used in bytes
    - vram_shared_bytes: Shared video memory (GTT) used in bytes
    """

    gpu_use: int = 0
    gpu_clock: int = 0
    gpu_temp: int = 0
    vram_bytes: int = 0
    vram_shared_bytes: int = 0


class GpuDevice(ABC):
    """
    Abstract base class representing an identified physical or virtual GPU device.
    """

    def __init__(self, gpu_id: str, name: str):
        self.gpu_id = gpu_id
        self.name = name

    @abstractmethod
    def get_telemetry(self) -> GpuTelemetry:
        pass


class GpuDeviceFinder(ABC):
    """
    Abstract base class for discovering GPUs on a specific platform/driver.
    """

    @abstractmethod
    def find_gpus(self) -> List[GpuDevice]:
        pass


class GpuMonitor:
    """
    Manager class that aggregates GPU finders per OS, handles gpu_id configuration validation,
    and delegates telemetry collection to the selected GpuDevice.
    """

    def __init__(self, daemon_config: DaemonConfig):
        self._gpu_id = daemon_config.gpu_id
        self._selected_gpu: Optional[GpuDevice] = None
        self._initialize_gpu()

    def _get_finders_for_os(self) -> List[GpuDeviceFinder]:
        if sys.platform.startswith("linux"):
            from .linux_amd import AmdLinuxGpuDeviceFinder

            return [AmdLinuxGpuDeviceFinder()]
        else:
            return []

    def _initialize_gpu(self):
        finders = self._get_finders_for_os()
        all_gpus: List[GpuDevice] = []
        for finder in finders:
            try:
                gpus = finder.find_gpus()
                if gpus:
                    all_gpus.extend(gpus)
            except Exception:
                logger.error(
                    "Error executing GPU finder %s",
                    finder.__class__.__name__,
                    exc_info=True,
                )

        if not all_gpus:
            logger.warning("No GPUs detected on system.")
            self._selected_gpu = None
            return

        gpu_id_str = str(self._gpu_id).strip().lower() if self._gpu_id else ""

        if not gpu_id_str:
            if len(all_gpus) > 1:
                gpu_list_str = "\n".join(
                    f"  - {g.gpu_id} - {g.name}" for g in all_gpus
                )
                err_msg = (
                    f"Multiple GPUs detected ({len(all_gpus)}), but no gpu_id was specified in config.\n"
                    f"Available GPUs:\n{gpu_list_str}\n"
                    "Please specify gpu_id (PCI Bus ID) in your config.toml."
                )
                logger.error(err_msg)
                raise ValueError(err_msg)
            else:
                self._selected_gpu = all_gpus[0]
        else:
            target_gpu = None
            for gpu in all_gpus:
                if gpu.gpu_id.lower() == gpu_id_str:
                    target_gpu = gpu
                    break

            if not target_gpu:
                gpu_list_str = "\n".join(
                    f"  - {g.gpu_id} - {g.name}" for g in all_gpus
                )
                err_msg = (
                    f"Configured gpu_id '{self._gpu_id}' was not found among available GPUs.\n"
                    f"Available GPUs:\n{gpu_list_str}"
                )
                logger.error(err_msg)
                raise ValueError(err_msg)

            self._selected_gpu = target_gpu

        if self._selected_gpu:
            logger.info(
                "Selected GPU device. name='%s' gpu_id=%s",
                self._selected_gpu.name,
                self._selected_gpu.gpu_id,
            )

    def get_telemetry(self) -> GpuTelemetry:
        if self._selected_gpu:
            return self._selected_gpu.get_telemetry()
        return GpuTelemetry()
