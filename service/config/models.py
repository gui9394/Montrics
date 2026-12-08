from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class DaemonConfig:
    gpu_id: str = ""  # PCI Bus ID (ex: "0000:03:00.0")
    net_interface: List[str] = field(default_factory=list)  # Interfaces de rede (ex: ["enp4s0"])
    device_serial_port: str = ""  # Caminho da porta serial (ex: "/dev/ttyUSB0")
    device_baud_rate: int = 460800  # Taxa de comunicação serial (padrão: 460800 bps)
    layout_file: str = "layouts/default_320x240/layout.yml"

    device_poll_interval: int = 1000  # Intervalo de envio serial em ms
    hardware_poll_interval: int = 500  # Intervalo de coleta de hardware em ms
    screen_rotation: str = ""  # "landscape", "landscape_inverted", "portrait", "portrait_inverted"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DaemonConfig":
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        if "net_interface" in valid_fields:
            raw_net = valid_fields["net_interface"]
            if isinstance(raw_net, str):
                stripped = raw_net.strip()
                valid_fields["net_interface"] = [stripped] if stripped else []
            elif isinstance(raw_net, (list, tuple)):
                valid_fields["net_interface"] = [
                    str(item).strip() for item in raw_net if str(item).strip()
                ]
            else:
                valid_fields["net_interface"] = []
        return cls(**valid_fields)
