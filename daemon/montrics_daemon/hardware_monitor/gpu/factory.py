import logging
import os
import re
import sys

from ..base import TelemetryProvider
from ..platform import host_os
from .core import GpuTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.gpu.factory")

_PCI_ID_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
_NVML_ID_RE = re.compile(r"^nvml:(\d+)$")


def load_nvml():
    """Importa ``pynvml`` (pacote ``nvidia-ml-py``) só quando um monitor NVIDIA é construído."""
    import pynvml

    return pynvml


def _open_nvml_provider(
    gpu_id: str,
    monitor_id: str,
    *,
    index: int | None = None,
    pci_bus_id: str | None = None,
) -> TelemetryProvider:
    try:
        from .nvml import NvmlGpuProvider

        provider = NvmlGpuProvider(
            gpu_id,
            nvml=load_nvml(),
            index=index,
            pci_bus_id=pci_bus_id,
        )
        provider.open()
        return provider
    except Exception as exc:
        logger.warning(
            "Monitor '%s': NVML indisponível para gpu_id %r (%s); usando provedor nulo.",
            monitor_id,
            gpu_id,
            exc,
        )
        return TelemetryProvider(GpuTelemetry)


def build_gpu_provider(
    gpu_id: str,
    sysfs_root: str = "/sys/bus/pci/devices",
    monitor_id: str = "",
) -> TelemetryProvider:
    if not gpu_id or not str(gpu_id).strip():
        logger.warning("gpu_id vazio; usando provedor nulo para GPU '%s'.", monitor_id)
        return TelemetryProvider(GpuTelemetry)

    normalized_gpu_id = str(gpu_id).strip().lower()
    host = host_os()

    if host == "windows":
        match = _NVML_ID_RE.match(normalized_gpu_id)
        if not match:
            logger.error(
                "Monitor '%s': gpu_id %r não é válido no Windows (esperado nvml:<índice>); "
                "usando provedor nulo.",
                monitor_id,
                gpu_id,
            )
            return TelemetryProvider(GpuTelemetry)
        return _open_nvml_provider(
            normalized_gpu_id, monitor_id, index=int(match.group(1))
        )

    if host != "linux":
        logger.warning(
            "Monitor '%s' sem implementação para a plataforma %s; usando provedor nulo.",
            monitor_id,
            sys.platform,
        )
        return TelemetryProvider(GpuTelemetry)

    nvml_match = _NVML_ID_RE.match(normalized_gpu_id)
    if nvml_match:
        return _open_nvml_provider(
            normalized_gpu_id, monitor_id, index=int(nvml_match.group(1))
        )

    if not _PCI_ID_RE.match(normalized_gpu_id):
        logger.error(
            "Monitor '%s': gpu_id inválido %r; usando provedor nulo.",
            monitor_id,
            gpu_id,
        )
        return TelemetryProvider(GpuTelemetry)

    device_dir = os.path.join(sysfs_root, normalized_gpu_id)
    if not os.path.isdir(device_dir):
        logger.error(
            "Monitor '%s': dispositivo GPU não encontrado para gpu_id %r em %s; "
            "usando provedor nulo.",
            monitor_id,
            normalized_gpu_id,
            device_dir,
        )
        return TelemetryProvider(GpuTelemetry)

    try:
        with open(os.path.join(device_dir, "vendor"), "r") as f:
            vendor = f.read().strip().lower()
    except OSError:
        vendor = ""

    if vendor == "0x1002":
        from .linux_amd import AmdLinuxGpuProvider

        return AmdLinuxGpuProvider(normalized_gpu_id, device_dir=device_dir)

    if vendor == "0x10de":
        return _open_nvml_provider(
            normalized_gpu_id, monitor_id, pci_bus_id=normalized_gpu_id
        )

    logger.warning(
        "Monitor '%s': vendor %r sem implementação para gpu_id %r; usando provedor nulo.",
        monitor_id,
        vendor,
        normalized_gpu_id,
    )
    return TelemetryProvider(GpuTelemetry)
