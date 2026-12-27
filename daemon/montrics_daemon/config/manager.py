import logging
import os
import sys
from typing import Mapping, Optional

import yaml

from .models import DaemonConfig

logger = logging.getLogger(__name__)


def resolve_config_path(
    platform: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
    home: Optional[str] = None,
) -> str:
    """Diretório de config do host. ``MONTRICS_CONFIG`` vence o padrão do sistema."""
    if platform is None:
        platform = sys.platform
    if environ is None:
        environ = os.environ
    if home is None:
        home = os.path.expanduser("~")

    override = str(environ.get("MONTRICS_CONFIG", "")).strip()
    if override:
        if override.startswith("~"):
            return os.path.expanduser(override)
        return override

    if platform == "win32":
        base = environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, "Montrics", "config.yml")

    legacy = os.path.join(home, ".config", "Montrics", "config.yml")
    xdg = str(environ.get("XDG_CONFIG_HOME", "")).strip()
    if not xdg:
        return legacy
    current = os.path.join(xdg, "Montrics", "config.yml")
    if not os.path.exists(current) and os.path.exists(legacy):
        return legacy
    return current


CONFIG_PATH = resolve_config_path()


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
