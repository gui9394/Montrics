from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class CpuTelemetry:
    """
    CPU and System RAM raw telemetry returned by CpuProvider.
    Values are provided in raw base units:
    - cpu_use: Percentage (0-100)
    - cpu_clock: Frequency in MHz
    - cpu_temp: Temperature in Celsius (°C)
    - ram_bytes: System memory used in bytes
    """
    cpu_use: int = 0
    cpu_clock: int = 0
    cpu_temp: int = 0
    ram_bytes: int = 0

class CpuProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> CpuTelemetry:
        pass

@dataclass
class GpuTelemetry:
    """
    GPU and VRAM raw telemetry returned by GpuProvider.
    Values are provided in raw base units:
    - gpu_use: Percentage (0-100)
    - gpu_clock: Frequency in MHz
    - gpu_temp: Temperature in Celsius (°C)
    - vram_bytes: Total video memory used (dedicated VRAM + shared GTT) in bytes
    """
    gpu_use: int = 0
    gpu_clock: int = 0
    gpu_temp: int = 0
    vram_bytes: int = 0

class GpuProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> GpuTelemetry:
        pass

@dataclass
class FrameTelemetry:
    """
    Framerate and Frametime telemetry returned by FrameProvider.
    - fps: Frames per second
    - ft: Frametime in milliseconds
    """
    fps: int = 0
    ft: float = 0.0

class FrameProvider(ABC):
    @abstractmethod
    def get_telemetry(self) -> FrameTelemetry:
        pass


