import logging
import os
import tomllib
from typing import Any, Dict
from .models import DaemonConfig

CONFIG_PATH = os.path.expanduser("~/.config/Montrics/config.toml")
logger = logging.getLogger(__name__)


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
            elif isinstance(v, list):
                items = []
                for item in v:
                    escaped = str(item).replace('\\', '\\\\').replace('"', '\\"')
                    items.append(f'"{escaped}"')
                lines.append(f'{k} = [{", ".join(items)}]')
        return "\n".join(lines) + "\n"

    def ensure_config_exists(self) -> None:
        if not os.path.exists(self.config_path):
            logger.info("Config file not found. Creating default config at: %s", self.config_path)
            try:
                os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
                default_config = DaemonConfig()
                with open(self.config_path, "w", encoding="utf-8") as f:
                    f.write(self.dump_toml(default_config))
                logger.info("Successfully created default config file at: %s", self.config_path)
            except Exception:
                logger.error("Failed to create default config file at: %s", self.config_path, exc_info=True)

    def load(self) -> DaemonConfig:
        self.ensure_config_exists()
        try:
            logger.info("Loading configuration from: %s", self.config_path)
            with open(self.config_path, "rb") as f:
                data = tomllib.load(f)
                config = DaemonConfig.from_dict(data)
                logger.info(
                    "Successfully loaded configuration (device_serial_port=%s, gpu_id=%s, net_interface=%s)",
                    config.device_serial_port,
                    config.gpu_id,
                    config.net_interface,
                )
                return config
        except Exception:
            logger.error("Error loading config file %s. Falling back to default configuration.", self.config_path, exc_info=True)
            return DaemonConfig()

    def save(self, config: DaemonConfig) -> None:
        try:
            logger.info("Saving configuration to: %s", self.config_path)
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                f.write(self.dump_toml(config))
            logger.info("Successfully saved configuration to: %s", self.config_path)
        except Exception:
            logger.error("Failed to save config file to: %s", self.config_path, exc_info=True)

