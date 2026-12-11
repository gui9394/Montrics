import logging
import os
from typing import Any, Callable, Dict, Optional

from config.models import DaemonConfig, HardwareConfig

from .cpu.core import CpuMonitor
from .frame.vulkan_layer import DEFAULT_VULKAN_PORT, VulkanFrameMonitor
from .gpu.core import GpuMonitor
from .memory.core import MemoryMonitor
from .net.core import NetMonitor
from .slots import ComponentMonitor

logger = logging.getLogger("hardware_monitor")

ComponentBuilder = Callable[[str, Dict[str, Any], HardwareConfig], ComponentMonitor]


def build_default_registry() -> Dict[str, ComponentBuilder]:
    """Cria o registro padrão de tipos de monitores suportados."""

    def _build_cpu(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        socket_id = int(cfg.get("socket_id", 0))
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=CpuMonitor(socket_id=socket_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_memory(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=MemoryMonitor(),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_amd_gpu(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        gpu_id = str(cfg.get("gpu_id", "") or "")
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=GpuMonitor(gpu_id=gpu_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_net(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        interfaces = cfg.get("interfaces", [])
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=NetMonitor(interfaces=interfaces),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_vulkan_frame(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        port = cfg.get("port")
        if port == DEFAULT_VULKAN_PORT and os.environ.get("MONTRICS_LAYER_PORT"):
            port = None
        return ComponentMonitor.listening(
            monitor_id=monitor_id,
            provider=VulkanFrameMonitor(port=port),
            idle_timeout=2.0,
        )

    return {
        "cpu": _build_cpu,
        "memory": _build_memory,
        "amd_gpu": _build_amd_gpu,
        "net": _build_net,
        "vulkan_frame": _build_vulkan_frame,
    }


class MonitorRegistry:
    """Resolve declarações de monitores de config.yml em ComponentMonitors isolados."""

    def __init__(self, builders: Optional[Dict[str, ComponentBuilder]] = None):
        self._builders: Dict[str, ComponentBuilder] = (
            dict(builders) if builders is not None else build_default_registry()
        )

    def register(self, monitor_type: str, builder: ComponentBuilder) -> None:
        self._builders[monitor_type] = builder

    def create_slot(
        self, monitor_id: str, cfg: Dict[str, Any], hardware_cfg: HardwareConfig
    ) -> ComponentMonitor:
        mon_type = cfg.get("type")
        if mon_type not in self._builders:
            raise ValueError(f"Unsupported monitor type '{mon_type}' for monitor '{monitor_id}'")
        return self._builders[mon_type](monitor_id, cfg, hardware_cfg)


class HardwareMonitor:
    """
    Composite provider that instantiates isolated ComponentMonitors from DaemonConfig
    and aggregates each monitor's nested dictionary contribution by monitor id.
    """

    def __init__(
        self,
        config: DaemonConfig,
        registry: Optional[MonitorRegistry] = None,
        slots: Optional[Dict[str, ComponentMonitor]] = None,
    ):
        self.config = config
        self.registry = registry or MonitorRegistry()
        self.slots: Dict[str, ComponentMonitor] = (
            dict(slots) if slots is not None else self._build_slots()
        )
        self._running = False
        logger.info(
            "Initialized HardwareMonitor with monitors=%s (poll_interval=%dms, stale_timeout=%dms)",
            list(self.slots.keys()),
            self.config.hardware.poll_interval,
            self.config.hardware.stale_timeout,
        )

    def _build_slots(self) -> Dict[str, ComponentMonitor]:
        created: Dict[str, ComponentMonitor] = {}
        try:
            for monitor_id, mon_cfg in self.config.monitors.items():
                created[monitor_id] = self.registry.create_slot(
                    monitor_id, mon_cfg, self.config.hardware
                )
        except Exception:
            for slot in created.values():
                slot.stop()
            raise
        return created

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        for slot in self.slots.values():
            slot.start()
        logger.info("All HardwareMonitor slots started.")

    def stop(self) -> None:
        logger.info("Stopping HardwareMonitor slots...")
        self._running = False
        for slot in self.slots.values():
            slot.request_stop()
        for slot in self.slots.values():
            slot.join(timeout=2.0)

    def get_telemetry(self) -> Dict[str, Dict[str, Any]]:
        return {
            monitor_id: slot.get_telemetry()
            for monitor_id, slot in self.slots.items()
        }
