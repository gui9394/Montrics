import os
import tomllib
from typing import Dict, Any
from .models import DaemonConfig

CONFIG_PATH = os.path.expanduser("~/.config/PcMon/config.toml")

class ConfigManager:
    def __init__(self, config_path: str = CONFIG_PATH):
        self.config_path = config_path

    def dump_toml(self, config: DaemonConfig) -> str:
        lines = []
        data = config.to_dict()
        for k, v in data.items():
            if isinstance(v, bool):
                lines.append(f'{k} = {"true" if v else "false"}')
            elif isinstance(v, (int, float)):
                lines.append(f'{k} = {v}')
            elif isinstance(v, str):
                escaped = v.replace('\\', '\\\\').replace('"', '\\"')
                lines.append(f'{k} = "{escaped}"')
        return "\n".join(lines) + "\n"

    def ensure_config_exists(self) -> None:
        if not os.path.exists(self.config_path):
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            default_config = DaemonConfig()
            with open(self.config_path, "w", encoding="utf-8") as f:
                f.write(self.dump_toml(default_config))

    def load(self) -> DaemonConfig:
        self.ensure_config_exists()
        try:
            with open(self.config_path, "rb") as f:
                data = tomllib.load(f)
                return DaemonConfig.from_dict(data)
        except Exception as e:
            print(f"Error loading config file {self.config_path}: {e}")
            return DaemonConfig()

    def save(self, config: DaemonConfig) -> None:
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write(self.dump_toml(config))
