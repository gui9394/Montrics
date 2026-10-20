from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass
class DaemonConfig:
    cpu_title: str = "CPU"
    cpu_subtitle_1: str = "System"
    cpu_subtitle_2: str = "Processor"
    gpu_title: str = "GPU"
    gpu_subtitle_1: str = "Graphics"
    gpu_subtitle_2: str = "Card"
    fps_title: str = "Framerate"
    ft_title: str = "Frametime"

    gpu_id: str = ""  # PCI Bus ID (e.g. "0000:03:00.0")
    device_serial_port: str = ""  # Serial port path (e.g. "/dev/serial/by-id/..." or "COM3")
    layout_file: str = "layouts/default_320x240.json"

    temp_unit: str = "C"  # "C", "°C", "F", "°F", "K"
    mem_unit: str = "GB"  # "GB", "MB"
    freq_unit: str = "MHz"  # "MHz", "GHz"

    bg_color: str = "#000000"
    device_poll_interval: int = 1000
    hardware_poll_interval: int = 500

    cpu_title_color: str = "#FFFFFF"
    cpu_subtitle_1_color: str = "#757575"
    cpu_subtitle_2_color: str = "#0068B5"
    cpu_vals_color: str = "#FFFFFF"
    cpu_units_color: str = "#B0BEC5"
    cpu_icon_color: str = "#0068B5"

    gpu_title_color: str = "#FFFFFF"
    gpu_subtitle_1_color: str = "#757575"
    gpu_subtitle_2_color: str = "#ED1C24"
    gpu_vals_color: str = "#FFFFFF"
    gpu_units_color: str = "#B0BEC5"
    gpu_icon_color: str = "#ED1C24"

    frame_val_color: str = "#FFFFFF"
    frame_unit_color: str = "#B0BEC5"

    fps_title_color: str = "#FFFFFF"
    fps_val_color: str = "#FFFFFF"
    fps_unit_color: str = "#B0BEC5"
    fps_icon_color: str = "#00E676"

    fps_app_chart_color: str = "#00E676"
    fps_app_min_chart_color: str = "#00A354"
    fps_out_chart_color: str = "#00B0FF"
    fps_out_min_chart_color: str = "#0277BD"

    fps_min_unit: str = "min"
    fps_min_val_color: str = "#FFFFFF"
    fps_min_unit_color: str = "#B0BEC5"
    fps_min_chart_color: str = "#00A354"

    ft_title_color: str = "#FFFFFF"
    ft_val_color: str = "#FFD600"
    ft_unit_color: str = "#B0BEC5"
    ft_chart_color: str = "#FFD600"
    ft_icon_color: str = "#FFD600"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DaemonConfig":
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid_fields)
