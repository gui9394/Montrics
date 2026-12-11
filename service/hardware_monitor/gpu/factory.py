import logging
import os
import re
import sys

from ..base import NullTelemetryProvider, TelemetryProvider
from .core import GpuTelemetry

logger = logging.getLogger("hardware_monitor.gpu.factory")

_PCI_ID_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")


def build_gpu_provider(
    gpu_id: str, sysfs_root: str = "/sys/bus/pci/devices"
) -> TelemetryProvider:
    if not gpu_id or not str(gpu_id).strip():
        logger.warning("gpu_id vazio; usando NullTelemetryProvider para GPU.")
        return NullTelemetryProvider(GpuTelemetry)

    if not sys.platform.startswith("linux"):
        return NullTelemetryProvider(GpuTelemetry)

    normalized_gpu_id = str(gpu_id).strip().lower()
    if not _PCI_ID_RE.match(normalized_gpu_id):
        raise ValueError(f"gpu_id inválido: {gpu_id!r}")

    device_dir = os.path.join(sysfs_root, normalized_gpu_id)
    if not os.path.isdir(device_dir):
        raise ValueError(
            f"Diretório do dispositivo GPU não encontrado para gpu_id "
            f"{normalized_gpu_id!r}: {device_dir}"
        )

    try:
        with open(os.path.join(device_dir, "vendor"), "r") as f:
            vendor = f.read().strip().lower()
    except OSError:
        vendor = ""

    if vendor == "0x1002":
        from .linux_amd import AmdLinuxGpuDevice

        return AmdLinuxGpuDevice(normalized_gpu_id, device_dir=device_dir)

    raise ValueError(
        f"Vendor sem implementação para gpu_id {normalized_gpu_id!r}: {vendor!r}"
    )
