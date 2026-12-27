"""GPU NVIDIA via NVML. Serve para GTX e demais placas do driver NVIDIA no Linux e no Windows."""

import logging
import os
from typing import Callable, Optional

from ..names import clean_hardware_name
from .core import GpuProvider, GpuTelemetry
from .wddm import query_adapter_memory, shared_vram_mb

logger = logging.getLogger("montrics_daemon.hardware_monitor.gpu.nvml")


class NvmlGpuProvider(GpuProvider):
    """Lê uso, clock gráfico, temperatura e VRAM.

    ``vram_use`` é a memória dedicada da NVML. No Windows, ``vram_shared`` é o
    Shared Usage do adaptador WDDM cujo dedicado está perto desse valor. No
    Linux não há esse contador e ``vram_shared`` fica 0.
    """

    def __init__(
        self,
        gpu_id: str,
        nvml=None,
        index: Optional[int] = None,
        pci_bus_id: Optional[str] = None,
        adapter_memory: Optional[Callable[[], list]] = None,
    ):
        super().__init__(gpu_id=gpu_id)
        self._nvml = nvml
        self._index = index
        self._pci_bus_id = pci_bus_id
        self._adapter_memory = adapter_memory
        self._handle = None
        self._opened = False

    def open(self) -> None:
        if self._opened:
            return
        if self._nvml is None:
            raise RuntimeError("NVML library is not loaded")
        self._nvml.nvmlInit()
        try:
            if self._index is not None:
                self._handle = self._nvml.nvmlDeviceGetHandleByIndex(self._index)
            else:
                self._handle = self._nvml.nvmlDeviceGetHandleByPciBusId(self._pci_bus_id)
        except Exception:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                logger.debug("NVML shutdown after failed open", exc_info=True)
            raise
        self._opened = True

    def close(self) -> None:
        if not self._opened:
            return
        self._opened = False
        self._handle = None
        try:
            self._nvml.nvmlShutdown()
        except Exception:
            logger.debug("NVML shutdown failed", exc_info=True)

    def read(self) -> GpuTelemetry:
        self.open()
        nvml = self._nvml
        handle = self._handle
        util = nvml.nvmlDeviceGetUtilizationRates(handle)
        clock = nvml.nvmlDeviceGetClockInfo(handle, nvml.NVML_CLOCK_GRAPHICS)
        temp = nvml.nvmlDeviceGetTemperature(handle, nvml.NVML_TEMPERATURE_GPU)
        memory = nvml.nvmlDeviceGetMemoryInfo(handle)
        used = int(memory.used)
        return GpuTelemetry(
            use=int(util.gpu),
            clock=int(clock),
            temp=int(temp),
            vram_use=round(used / (1024**2)),
            vram_shared=self._shared_mb(used),
            name=self._device_name(nvml, handle),
        )

    @staticmethod
    def _device_name(nvml, handle) -> str:
        try:
            raw = nvml.nvmlDeviceGetName(handle)
        except Exception:
            logger.debug("NVML device name unavailable", exc_info=True)
            return ""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        return clean_hardware_name(str(raw))

    def _shared_mb(self, dedicated_used: int) -> int:
        reader = self._adapter_memory
        if reader is None and os.name == "nt":
            reader = query_adapter_memory
        if reader is None:
            return 0
        try:
            return shared_vram_mb(reader(), dedicated_used)
        except Exception:
            logger.debug("WDDM shared memory unavailable", exc_info=True)
            return 0
