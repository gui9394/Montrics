import logging
import os

import yaml

from .models import DaemonConfig

CONFIG_PATH = os.path.expanduser("~/.config/Montrics/config.yml")
logger = logging.getLogger(__name__)


class ConfigManager:
    def __init__(self, config_path: str = CONFIG_PATH):
        self.config_path = config_path

    def dump_yaml(self, config: DaemonConfig) -> str:
        return yaml.safe_dump(config.to_dict(), sort_keys=False, allow_unicode=True)

    def ensure_config_exists(self) -> None:
        if not os.path.exists(self.config_path):
            logger.info("Config file not found. Creating default config at: %s", self.config_path)
            try:
                os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
                default_config = DaemonConfig()
                with open(self.config_path, "w", encoding="utf-8") as f:
                    f.write(self.dump_yaml(default_config))
                logger.info("Successfully created default config file at: %s", self.config_path)
            except Exception:
                logger.error("Failed to create default config file at: %s", self.config_path, exc_info=True)

    def load(self) -> DaemonConfig:
        self.ensure_config_exists()
        try:
            logger.info("Loading configuration from: %s", self.config_path)
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except (OSError, yaml.YAMLError):
            logger.error(
                "Error loading config file %s. Falling back to default configuration.",
                self.config_path,
                exc_info=True,
            )
            return DaemonConfig()

        if data is None:
            data = {}
        elif not isinstance(data, dict):
            logger.error(
                "Invalid root structure in %s (expected mapping). Falling back to default configuration.",
                self.config_path,
            )
            return DaemonConfig()

        config = DaemonConfig.from_dict(data)
        logger.info(
            "Successfully loaded configuration (serial_port=%s, monitors=%s)",
            config.device.serial_port,
            list(config.monitors.keys()),
        )
        return config

    def save(self, config: DaemonConfig) -> None:
        try:
            logger.info("Saving configuration to: %s", self.config_path)
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                f.write(self.dump_yaml(config))
            logger.info("Successfully saved configuration to: %s", self.config_path)
        except Exception:
            logger.error("Failed to save config file to: %s", self.config_path, exc_info=True)
