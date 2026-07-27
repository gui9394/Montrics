import os
import glob
from .base_provider import GpuProvider, GpuTelemetry

class AmdSysfsGPUProvider(GpuProvider):
    """
    AMD GPU provider reading directly from sysfs (amdgpu driver).
    """
    def __init__(self):
        self.device_dir, self.hwmon_dir = self._find_amd_paths()
        
    def _find_amd_paths(self):
        # Find the card directory that has gpu_busy_percent (AMD specific)
        for card_path in glob.glob("/sys/class/drm/card*/device"):
            if os.path.exists(os.path.join(card_path, "gpu_busy_percent")):
                # Found the AMD device dir
                hwmon_paths = glob.glob(os.path.join(card_path, "hwmon", "hwmon*"))
                hwmon_dir = hwmon_paths[0] if hwmon_paths else None
                return card_path, hwmon_dir
        return None, None

    def _read_file(self, path, default=0):
        if not path or not os.path.exists(path): return default
        try:
            with open(path, "r") as f:
                return f.read().strip()
        except:
            return default

    def get_telemetry(self) -> GpuTelemetry:
        use = 0
        clock = 0
        temp = 0
        vram_bytes = 0

        if self.device_dir:
            val_use = self._read_file(os.path.join(self.device_dir, "gpu_busy_percent"))
            use = int(val_use) if val_use else 0

            val_vram = self._read_file(os.path.join(self.device_dir, "mem_info_vram_used"))
            val_gtt = self._read_file(os.path.join(self.device_dir, "mem_info_gtt_used"))
            vram_bytes = (int(val_vram) if val_vram else 0) + (int(val_gtt) if val_gtt else 0)

        if self.hwmon_dir:
            val_clock = self._read_file(os.path.join(self.hwmon_dir, "freq1_input"))
            clock = int(val_clock) // 1000000 if val_clock else 0

            val_temp = self._read_file(os.path.join(self.hwmon_dir, "temp1_input"))
            temp = int(val_temp) // 1000 if val_temp else 0

        return GpuTelemetry(
            gpu_use=use,
            gpu_clock=clock,
            gpu_temp=temp,
            vram_bytes=vram_bytes
        )


