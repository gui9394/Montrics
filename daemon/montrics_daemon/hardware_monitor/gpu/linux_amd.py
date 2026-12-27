import glob
import logging
import os
import re
from typing import Optional

from ..names import clean_hardware_name
from .core import GpuProvider, GpuTelemetry

logger = logging.getLogger("montrics_daemon.hardware_monitor.gpu.linux.amd")

AMDGPU_IDS_PATH = "/usr/share/libdrm/amdgpu.ids"


def _read_file(path: str, default: str = "") -> str:
    if not path or not os.path.exists(path):
        return default
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except Exception:
        logger.error("Error reading sysfs file: %s", path, exc_info=True)
        return default


def _name_from_ids(device: Optional[str], revision: Optional[str]) -> str:
    """Nome na tabela do libdrm, indexada por ``device`` e ``revision`` do sysfs."""
    if not device or not revision:
        return ""
    try:
        wanted = (int(device, 16), int(revision, 16))
        with open(AMDGPU_IDS_PATH, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                fields = [field.strip() for field in line.split(",", 2)]
                if len(fields) != 3 or fields[0].startswith("#"):
                    continue
                if (int(fields[0], 16), int(fields[1], 16)) == wanted:
                    return fields[2]
    except (OSError, ValueError):
        return ""
    return ""


class AmdLinuxGpuProvider(GpuProvider):
    """
    Identified AMD GPU device reading directly from sysfs (amdgpu driver).
    """

    def __init__(
        self,
        gpu_id: str,
        device_dir: Optional[str] = None,
        hwmon_dir: Optional[str] = None,
    ):
        super().__init__(gpu_id=gpu_id)
        if device_dir is None:
            device_dir = os.path.join("/sys/bus/pci/devices", gpu_id)
        self.device_dir = device_dir
        self._name: Optional[str] = None
        if hwmon_dir is None:
            hwmon_paths = sorted(
                glob.glob(os.path.join(device_dir, "hwmon", "hwmon*"))
            )
            hwmon_dir = hwmon_paths[0] if hwmon_paths else None
        self.hwmon_dir = hwmon_dir

    def _get_gpu_use(self) -> int:
        if not self.device_dir:
            return 0
        val = _read_file(os.path.join(self.device_dir, "gpu_busy_percent"))
        try:
            return int(val)
        except (ValueError, TypeError):
            return 0

    def _get_gpu_clock(self) -> int:
        if self.hwmon_dir:
            for freq_file in ("freq1_input", "freq2_input"):
                val = _read_file(os.path.join(self.hwmon_dir, freq_file))
                if val:
                    try:
                        clock_hz = int(val)
                        if clock_hz > 0:
                            return clock_hz // 1_000_000
                    except (ValueError, TypeError):
                        pass

        if self.device_dir:
            sclk_content = _read_file(os.path.join(self.device_dir, "pp_dpm_sclk"))
            if sclk_content:
                for line in sclk_content.splitlines():
                    if "*" in line:
                        match = re.search(r"(\d+)\s*mhz", line, re.IGNORECASE)
                        if match:
                            return int(match.group(1))

        return 0

    def _get_gpu_temp(self) -> int:
        if not self.hwmon_dir:
            return 0

        temp_inputs = glob.glob(os.path.join(self.hwmon_dir, "temp*_input"))
        if not temp_inputs:
            return 0

        edge_temp = None
        first_valid_temp = None

        for t_file in sorted(temp_inputs):
            val = _read_file(t_file)
            if not val:
                continue

            try:
                temp_c = int(val) // 1000
                if temp_c <= 0 or temp_c > 150:
                    continue

                if first_valid_temp is None:
                    first_valid_temp = temp_c

                label_file = t_file.replace("_input", "_label")
                label = _read_file(label_file).lower()

                if "edge" in label or "gpu" in label:
                    edge_temp = temp_c
                    break
                elif "junction" in label or "hotspot" in label:
                    if edge_temp is None:
                        edge_temp = temp_c
            except (ValueError, TypeError):
                pass

        if edge_temp is not None:
            return edge_temp
        if first_valid_temp is not None:
            return first_valid_temp

        return 0

    def _read_sysfs_bytes(self, filename: str) -> int:
        if not self.device_dir:
            return 0

        raw = _read_file(os.path.join(self.device_dir, filename))
        if not raw:
            return 0
        try:
            return max(0, int(raw))
        except (ValueError, TypeError):
            return 0

    def _get_vram_bytes(self) -> int:
        return self._read_sysfs_bytes("mem_info_vram_used")

    def _get_vram_shared_bytes(self) -> int:
        return self._read_sysfs_bytes("mem_info_gtt_used")

    def _get_name(self) -> str:
        if self._name is None:
            self._name = self._resolve_name()
        return self._name

    def _resolve_name(self) -> str:
        if not self.device_dir:
            return ""
        product = _read_file(os.path.join(self.device_dir, "product_name"))
        if not product:
            product = _name_from_ids(
                _read_file(os.path.join(self.device_dir, "device")),
                _read_file(os.path.join(self.device_dir, "revision")),
            )
        return clean_hardware_name(product or "AMD GPU")

    def read(self) -> GpuTelemetry:
        return GpuTelemetry(
            use=self._get_gpu_use(),
            clock=int(self._get_gpu_clock()),
            temp=int(self._get_gpu_temp()),
            vram_use=round(self._get_vram_bytes() / (1024**2)),
            vram_shared=round(self._get_vram_shared_bytes() / (1024**2)),
            name=self._get_name(),
        )
