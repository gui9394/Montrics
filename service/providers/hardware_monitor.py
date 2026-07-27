from typing import Dict, Any, Union
from .base_provider import CpuProvider, GpuProvider, FrameProvider
from config.models import DaemonConfig

class HardwareMonitor:
    """
    Composite provider that aggregates data from CPU, GPU, and Frame providers
    and applies unit conversions according to DaemonConfig.
    """
    def __init__(self, cpu: CpuProvider, gpu: GpuProvider, frame: FrameProvider, config: DaemonConfig):
        self.cpu = cpu
        self.gpu = gpu
        self.frame = frame
        self.config = config

    def _convert_temp(self, temp_c: int) -> int:
        unit = (self.config.temp_unit or "C").upper().strip()
        if unit in ("F", "°F", "FAHRENHEIT"):
            return round(temp_c * 9 / 5 + 32)
        elif unit in ("K", "KELVIN"):
            return round(temp_c + 273.15)
        # Default Celsius ("C", "°C")
        return temp_c

    def _convert_freq(self, freq_mhz: int) -> Union[float, int]:
        unit = (self.config.freq_unit or "MHz").strip()
        if unit.lower() == "ghz":
            return round(freq_mhz / 1000.0, 2)
        # Default MHz
        return freq_mhz

    def _convert_mem(self, mem_bytes: int) -> float:
        unit = (self.config.mem_unit or "GB").upper().strip()
        if unit == "MB":
            return round(mem_bytes / (1024 ** 2), 1)
        # Default GB
        return round(mem_bytes / (1024 ** 3), 1)

    def get_telemetry(self) -> Dict[str, Any]:
        cpu_t = self.cpu.get_telemetry()
        gpu_t = self.gpu.get_telemetry()
        frame_t = self.frame.get_telemetry()

        return {
            "type": "data",
            "cpu_use": cpu_t.cpu_use,
            "cpu_clock": self._convert_freq(cpu_t.cpu_clock),
            "cpu_temp": self._convert_temp(cpu_t.cpu_temp),
            "ram_use": self._convert_mem(cpu_t.ram_bytes),
            
            "gpu_use": gpu_t.gpu_use,
            "gpu_clock": self._convert_freq(gpu_t.gpu_clock),
            "gpu_temp": self._convert_temp(gpu_t.gpu_temp),
            "vram_use": self._convert_mem(gpu_t.vram_bytes),
            
            "fps": frame_t.fps,
            "ft": frame_t.ft
        }


