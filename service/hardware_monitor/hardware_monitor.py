import logging
import os
from typing import Any, Callable, Dict, Optional, Tuple

from config.models import DaemonConfig, HardwareConfig

from .component_monitor import ComponentMonitor
from .cpu.core import build_cpu_provider
from .frame.vulkan_layer import DEFAULT_VULKAN_PORT, VulkanFrameProvider
from .gpu.factory import build_gpu_provider
from .memory.core import build_memory_provider
from .network.core import build_network_provider

logger = logging.getLogger("hardware_monitor")

ComponentBuilder = Callable[[str, Dict[str, Any], HardwareConfig], ComponentMonitor]


def build_default_registry() -> Dict[str, ComponentBuilder]:
    """Cria o registro padrão de tipos de monitores suportados."""

    def _build_cpu(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        socket_id = int(cfg.get("socket_id", 0))
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=build_cpu_provider(socket_id=socket_id, monitor_id=monitor_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_memory(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=build_memory_provider(monitor_id=monitor_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_gpu(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        gpu_id = str(cfg.get("gpu_id", "") or "")
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=build_gpu_provider(gpu_id=gpu_id, monitor_id=monitor_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_network(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        interfaces = cfg.get("interfaces", [])
        return ComponentMonitor.polling(
            monitor_id=monitor_id,
            provider=build_network_provider(interfaces=interfaces, monitor_id=monitor_id),
            poll_interval=float(hw.poll_interval) / 1000.0,
            stale_timeout=float(hw.stale_timeout) / 1000.0,
        )

    def _build_vulkan_frame(monitor_id: str, cfg: Dict[str, Any], hw: HardwareConfig) -> ComponentMonitor:
        port = cfg.get("port")
        if port == DEFAULT_VULKAN_PORT and os.environ.get("MONTRICS_LAYER_PORT"):
            port = None
        return ComponentMonitor.listening(
            monitor_id=monitor_id,
            provider=VulkanFrameProvider(port=port),
            idle_timeout=2.0,
        )

    return {
        "cpu": _build_cpu,
        "memory": _build_memory,
        "gpu": _build_gpu,
        "network": _build_network,
        "vulkan_frame": _build_vulkan_frame,
    }


class ComponentRegistry:
    """Resolve declarações de monitores de config.yml em ComponentMonitors isolados."""

    def __init__(self, builders: Optional[Dict[str, ComponentBuilder]] = None):
        self._builders: Dict[str, ComponentBuilder] = (
            dict(builders) if builders is not None else build_default_registry()
        )

    def register(self, monitor_type: str, builder: ComponentBuilder) -> None:
        self._builders[monitor_type] = builder

    def create_component(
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
        registry: Optional[ComponentRegistry] = None,
        components: Optional[Dict[str, ComponentMonitor]] = None,
    ):
        self.config = config
        self.registry = registry or ComponentRegistry()
        self.components: Dict[str, ComponentMonitor] = (
            dict(components) if components is not None else self._build_components()
        )
        self._running = False
        logger.info(
            "Initialized HardwareMonitor with monitors=%s (poll_interval=%dms, stale_timeout=%dms)",
            list(self.components.keys()),
            self.config.hardware.poll_interval,
            self.config.hardware.stale_timeout,
        )

    def _build_components(self) -> Dict[str, ComponentMonitor]:
        created: Dict[str, ComponentMonitor] = {}
        monitor_id = ""
        try:
            for monitor_id, mon_cfg in self.config.monitors.items():
                created[monitor_id] = self.registry.create_component(
                    monitor_id, mon_cfg, self.config.hardware
                )
        except Exception:
            logger.error("Falha inesperada ao construir monitor '%s'", monitor_id, exc_info=True)
            for component in created.values():
                component.stop()
            raise
        return created

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        for component in self.components.values():
            component.start()
        logger.info("All HardwareMonitor components started.")

    def stop(self) -> None:
        logger.info("Stopping HardwareMonitor components...")
        self._running = False
        for component in self.components.values():
            component.request_stop()
        for component in self.components.values():
            component.join(timeout=2.0)

    def snapshot(self) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, bool]]:
        """Retorna (payload por monitor, disponibilidade por monitor) em uma única passada."""
        payload: Dict[str, Dict[str, Any]] = {}
        available: Dict[str, bool] = {}
        for monitor_id, component in self.components.items():
            payload[monitor_id], available[monitor_id] = component.get_snapshot()
        return payload, available

    def get_telemetry(self) -> Dict[str, Dict[str, Any]]:
        return self.snapshot()[0]
