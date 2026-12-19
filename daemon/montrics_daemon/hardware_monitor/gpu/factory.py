import logging
import os
import re
import sys

from ..base import TelemetryProvider
from .core import GpuTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.gpu.factory")

_PCI_ID_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")


def build_gpu_provider(
    gpu_id: str,
    sysfs_root: str = "/sys/bus/pci/devices",
    monitor_id: str = "",
) -> TelemetryProvider:
    if not gpu_id or not str(gpu_id).strip():
        logger.warning("gpu_id vazio; usando provedor nulo para GPU '%s'.", monitor_id)
        return TelemetryProvider(GpuTelemetry)

    if not sys.platform.startswith("linux"):
        logger.warning(
            "Monitor '%s' sem implementação para a plataforma %s; usando provedor nulo.",
            monitor_id,
            sys.platform,
        )
        return TelemetryProvider(GpuTelemetry)

    normalized_gpu_id = str(gpu_id).strip().lower()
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

    logger.warning(
        "Monitor '%s': vendor %r sem implementação para gpu_id %r; usando provedor nulo.",
        monitor_id,
        vendor,
        normalized_gpu_id,
    )
    return TelemetryProvider(GpuTelemetry)
