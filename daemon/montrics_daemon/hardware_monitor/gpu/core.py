from dataclasses import dataclass

from ..base import TelemetryProvider


@dataclass
class GpuTelemetry:
    """
    GPU telemetry in canonical payload units:
    - use: Percentage (0-100)
    - clock: Frequency in MHz
    - temp: Temperature in Celsius (°C)
    - vram_use: Dedicated video memory used in MB
    - vram_shared: Shared video memory (GTT) used in MB
    """

    use: int = 0
    clock: int = 0
    temp: int = 0
    vram_use: int = 0
    vram_shared: int = 0
    name: str = ""


class GpuProvider(TelemetryProvider):
    """
    Abstract base class representing an identified physical or virtual GPU device.
    """


    def __init__(self, gpu_id: str):
        super().__init__(GpuTelemetry)
        self.gpu_id = gpu_id
