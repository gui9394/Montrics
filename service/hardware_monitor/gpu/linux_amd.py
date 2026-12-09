import glob
import logging
import os
import re
from typing import List, Optional

from .core import GpuDevice, GpuDeviceFinder, GpuTelemetry

logger = logging.getLogger("hardware_monitor.gpu.linux.amd")


def _read_file(path: str, default: str = "") -> str:
    if not path or not os.path.exists(path):
        return default
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except Exception:
        logger.error("Error reading sysfs file: %s", path, exc_info=True)
        return default


class AmdLinuxGpuDevice(GpuDevice):
    """
    Identified AMD GPU device reading directly from sysfs (amdgpu driver).
    """

    def __init__(
        self,
        card_name: str,
        name: str,
        pci_id: str,
        device_dir: str,
        hwmon_dir: Optional[str],
    ):
        super().__init__(gpu_id=pci_id, name=name)
        self.card_name = card_name
        self.device_dir = device_dir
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

    def get_telemetry(self) -> GpuTelemetry:
        return GpuTelemetry(
            gpu_use=self._get_gpu_use(),
            gpu_clock=self._get_gpu_clock(),
            gpu_temp=self._get_gpu_temp(),
            vram_bytes=self._get_vram_bytes(),
            vram_shared_bytes=self._get_vram_shared_bytes(),
        )


class AmdLinuxGpuDeviceFinder(GpuDeviceFinder):
    """
    Device finder for AMD GPUs on Linux via sysfs.
    """

    def _get_gpu_friendly_name(self, card_path: str, pci_id: str) -> str:
        for sysfs_file in ("product_name", "label", "model"):
            fpath = os.path.join(card_path, sysfs_file)
            if os.path.exists(fpath):
                val = _read_file(fpath)
                if val:
                    return val

        if pci_id:
            try:
                import subprocess

                out = subprocess.check_output(
                    ["lspci", "-s", pci_id],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=2.0,
                ).strip()
                if out:
                    if ":" in out:
                        dev_info = out.split(":", 2)[-1].strip()
                        dev_info = re.sub(r"\s*\(rev\s+[0-9a-fA-F]+\)", "", dev_info)
                        brackets = re.findall(r"\[([^\]]+)\]", dev_info)
                        if brackets:
                            for b in reversed(brackets):
                                if "AMD" not in b.upper() or len(brackets) == 1:
                                    return b.strip()
                            return brackets[-1].strip()
                        return dev_info
            except Exception:
                pass

        return f"AMD GPU ({pci_id})"

    def find_gpus(self) -> List[GpuDevice]:
        gpus: List[GpuDevice] = []
        for card_path in sorted(glob.glob("/sys/class/drm/card*/device")):
            is_amd = False

            if os.path.exists(os.path.join(card_path, "gpu_busy_percent")):
                is_amd = True
            else:
                vendor = _read_file(os.path.join(card_path, "vendor"))
                if vendor and "1002" in vendor.lower():
                    is_amd = True

            if is_amd:
                card_name = os.path.basename(os.path.dirname(card_path))
                real_path = os.path.realpath(card_path)
                pci_id = os.path.basename(real_path)
                friendly_name = self._get_gpu_friendly_name(card_path, pci_id)

                hwmon_paths = glob.glob(os.path.join(card_path, "hwmon", "hwmon*"))
                hwmon_dir = hwmon_paths[0] if hwmon_paths else None

                if not hwmon_dir:
                    for h_path in glob.glob("/sys/class/hwmon/hwmon*"):
                        name = _read_file(os.path.join(h_path, "name"))
                        if name == "amdgpu":
                            hwmon_dir = h_path
                            break

                gpu_device = AmdLinuxGpuDevice(
                    card_name=card_name,
                    name=friendly_name,
                    pci_id=pci_id,
                    device_dir=card_path,
                    hwmon_dir=hwmon_dir,
                )
                gpus.append(gpu_device)
        return gpus
