import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict

MONITOR_ID_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED_MONITOR_IDS = frozenset({"type", "_status"})
SUPPORTED_MONITOR_TYPES = frozenset(
    {"cpu", "memory", "gpu", "network", "vulkan_frame", "frame_udp"}
)


def default_monitors() -> Dict[str, Dict[str, Any]]:
    """Retorna a configuração padrão de monitores equivalentes aos layouts do repositório."""
    return {
        "cpu": {"type": "cpu", "socket_id": 0},
        "ram": {"type": "memory"},
        "gpu": {"type": "gpu", "gpu_id": ""},
        "net": {"type": "network", "interfaces": []},
        "frame": {"type": "vulkan_frame", "port": 9881},
    }


def validate_monitor_id(monitor_id: Any) -> str:
    """Valida que a chave do monitor é um identificador seguro e não reservado."""
    if not isinstance(monitor_id, str) or not monitor_id:
        raise ValueError(f"Invalid monitor id {monitor_id!r}: expected non-empty string.")
    if monitor_id in RESERVED_MONITOR_IDS:
        raise ValueError(f"Monitor id '{monitor_id}' is reserved and cannot be used.")
    if not MONITOR_ID_PATTERN.match(monitor_id):
        raise ValueError(
            f"Invalid monitor id '{monitor_id}': must match [A-Za-z_][A-Za-z0-9_]* (no dots)."
        )
    return monitor_id


def validate_monitors_map(raw_monitors: Any) -> Dict[str, Dict[str, Any]]:
    """Valida e normaliza o mapa de monitores declarado em config.yml."""
    if not isinstance(raw_monitors, dict):
        raise ValueError("Configuration field 'monitors' must be a mapping of monitor_id -> config.")

    normalized: Dict[str, Dict[str, Any]] = {}
    for monitor_id, raw_cfg in raw_monitors.items():
        valid_id = validate_monitor_id(monitor_id)
        if not isinstance(raw_cfg, dict):
            raise ValueError(f"Monitor '{valid_id}' configuration must be a mapping.")

        mon_type = raw_cfg.get("type")
        if not isinstance(mon_type, str) or mon_type not in SUPPORTED_MONITOR_TYPES:
            raise ValueError(
                f"Monitor '{valid_id}' has unsupported type {mon_type!r}. "
                f"Supported types: {sorted(SUPPORTED_MONITOR_TYPES)}"
            )

        entry = dict(raw_cfg)
        if mon_type == "network" and "interfaces" in entry:
            raw_ifaces = entry["interfaces"]
            if isinstance(raw_ifaces, str):
                stripped = raw_ifaces.strip()
                entry["interfaces"] = [stripped] if stripped else []
            elif isinstance(raw_ifaces, (list, tuple)):
                entry["interfaces"] = [str(i).strip() for i in raw_ifaces if str(i).strip()]
            else:
                entry["interfaces"] = []

        normalized[valid_id] = entry

    return normalized


@dataclass
class DeviceConfig:
    serial_port: str = ""
    baud_rate: int = 460800
    poll_interval: int = 1000
    layout_file: str = "layouts/default_320x240/layout.yml"
    screen_rotation: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DeviceConfig":
        if not isinstance(data, dict):
            return cls()
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid_fields)


@dataclass
class HardwareConfig:
    poll_interval: int = 500
    stale_timeout: int = 2000

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HardwareConfig":
        if not isinstance(data, dict):
            return cls()
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid_fields)


@dataclass
class DaemonConfig:
    device: DeviceConfig = field(default_factory=DeviceConfig)
    hardware: HardwareConfig = field(default_factory=HardwareConfig)
    monitors: Dict[str, Dict[str, Any]] = field(default_factory=default_monitors)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device": asdict(self.device),
            "hardware": asdict(self.hardware),
            "monitors": {k: dict(v) for k, v in self.monitors.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DaemonConfig":
        if not isinstance(data, dict):
            return cls()

        device = DeviceConfig.from_dict(data.get("device", {}))
        hardware = HardwareConfig.from_dict(data.get("hardware", {}))

        if "monitors" in data and data["monitors"] is not None:
            monitors = validate_monitors_map(data["monitors"])
        else:
            monitors = default_monitors()

        return cls(device=device, hardware=hardware, monitors=monitors)
