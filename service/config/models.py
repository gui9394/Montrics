from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass
class DaemonConfig:
    gpu_id: str = ""  # PCI Bus ID (ex: "0000:03:00.0")
    device_serial_port: str = ""  # Caminho da porta serial (ex: "/dev/ttyUSB0")
    device_baud_rate: int = 460800  # Taxa de comunicação serial (padrão: 460800 bps)
    layout_file: str = "layouts/default_320x240/layout.yml"

    temp_unit: str = "C"  # "C", "°C", "F", "°F", "K"
    mem_unit: str = "GB"  # "GB", "MB"
    freq_unit: str = "MHz"  # "MHz", "GHz"

    device_poll_interval: int = 1000  # Intervalo de envio serial em ms
    hardware_poll_interval: int = 500  # Intervalo de coleta de hardware em ms
    screen_rotation: str = ""  # "landscape", "landscape_inverted", "portrait", "portrait_inverted"
    frame_source: str = "vulkan"  # "vulkan" ou "mangohud"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DaemonConfig":
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid_fields)
