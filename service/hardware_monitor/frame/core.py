from abc import abstractmethod
from dataclasses import dataclass

from ..base import TelemetryProvider


@dataclass
class FrameTelemetry:
    """
    Framerate and Frametime telemetry returned by FrameProvider.
    - fps_app: Native engine/application FPS
    - fps_app_min: Native engine 1% Low FPS
    - ft_app: Native engine frametime (ms)
    - fps_out: Display output FPS (including Frame Generation)
    - fps_out_min: Display output 1% Low FPS
    - ft_out: Display output frametime (ms)
    """

    fps_app: int = 0
    fps_app_min: int = 0
    ft_app: float = 0.0

    fps_out: int = 0
    fps_out_min: int = 0
    ft_out: float = 0.0

    fg_active: bool = False


class FrameMonitor(TelemetryProvider):
    @abstractmethod
    def get_telemetry(self) -> FrameTelemetry:
        pass
