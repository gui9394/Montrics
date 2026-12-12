"""Coleta de telemetria de hardware do daemon Montrics.

Contrato de disponibilidade: `ComponentMonitor.get_snapshot()` devolve
`(payload, disponivel)` e `HardwareMonitor.snapshot()` devolve
`(payloads_por_id, disponibilidade_por_id)`. "Disponível" significa que o
monitor publicou amostra válida e ela não expirou; o payload continua canônico
zerado nos dois casos, então consumidores que precisam distinguir ausência de
um zero real devem usar o segundo elemento.

O `SerialDevice` publica esse mapa no pacote `data` sob a chave reservada
`_status` (`{"_status": {"cpu": true, "gpu": false}}`). `_status` é um
namespace reservado: não pode ser usado como id de monitor em `config.yml`.
"""

from .base import TelemetryProvider
from .component_monitor import ComponentMonitor, ComponentPolicy
from .cpu.core import CpuTelemetry, build_cpu_provider
from .frame.core import FrameProvider, FrameTelemetry
from .frame.vulkan_layer import VulkanFrameProvider
from .gpu.core import GpuProvider, GpuTelemetry
from .gpu.factory import build_gpu_provider
from .hardware_monitor import ComponentRegistry, HardwareMonitor
from .memory.core import MemoryTelemetry, build_memory_provider
from .network.core import NetworkTelemetry, build_network_provider

__all__ = [
    "TelemetryProvider",
    "CpuTelemetry",
    "build_cpu_provider",
    "MemoryTelemetry",
    "build_memory_provider",
    "GpuProvider",
    "GpuTelemetry",
    "build_gpu_provider",
    "FrameProvider",
    "FrameTelemetry",
    "VulkanFrameProvider",
    "NetworkTelemetry",
    "build_network_provider",
    "ComponentMonitor",
    "ComponentPolicy",
    "ComponentRegistry",
    "HardwareMonitor",
]
