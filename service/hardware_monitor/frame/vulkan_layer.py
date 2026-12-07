import json
import logging
import os
import re
import socket
import threading
import time
from typing import Any, Optional

from .core import FrameMonitor, FrameTelemetry

logger = logging.getLogger("hardware_monitor.frame.vulkan_layer")

DEFAULT_VULKAN_PORT = 9881


class VulkanFrameMonitor(FrameMonitor):
    """
    Provider that listens on a fixed UDP socket port (9881) for incoming
    telemetry from the Vulkan Implicit Layer. The port can also be customized
    via constructor or the MONTRICS_LAYER_PORT environment variable.
    """

    def __init__(self, port: Optional[int] = None):
        self.fps_app = 0
        self.fps_app_min = -1
        self.ft_app = 0.0

        self.fps_out = 0
        self.fps_out_min = -1
        self.ft_out = 0.0
        self.fg_active = False

        self.last_update = time.time()
        if port is not None:
            self.port = port
        else:
            env_p = os.environ.get("MONTRICS_LAYER_PORT")
            self.port = int(env_p) if env_p and env_p.isdigit() else DEFAULT_VULKAN_PORT

        self._running = True
        self.sock = None
        self._bind_socket()

        self.thread = threading.Thread(
            target=self._listen_loop, name="VulkanUdpListenerThread", daemon=True
        )
        self.thread.start()
        logger.info(
            "Vulkan telemetry listener started on UDP port %d", self.port
        )

    def stop(self):
        self._running = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass

    def _bind_socket(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(("127.0.0.1", self.port))
            logger.info("Successfully bound to Vulkan UDP port %d", self.port)
        except OSError:
            logger.error("Could not bind to Vulkan UDP port %d", self.port, exc_info=True)

    @staticmethod
    def _parse_payload(raw_str: str) -> dict:
        try:
            return json.loads(raw_str)
        except (json.JSONDecodeError, ValueError):
            # Suporta processos/jogos que estejam rodando com a layer compilada sob
            # locale com vírgula decimal (ex: "ft_app":603,68 ao invés de 603.68)
            sanitized = re.sub(
                r":\s*(-?\d+),(\d+(?:[eE][+-]?\d+)?)\s*(?=[,\}\s])",
                r": \1.\2",
                raw_str,
            )
            return json.loads(sanitized)

    @staticmethod
    def _parse_number(val: Any, default: float = 0.0) -> float:
        if val is None:
            return default
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            try:
                return float(val.replace(",", ".").strip())
            except ValueError:
                return default
        return default

    def _listen_loop(self):
        logger.info("Entering Vulkan telemetry UDP receive loop.")
        while self._running:
            try:
                data, addr = self.sock.recvfrom(1024)
                if not data:
                    continue
                logger.debug("Received Vulkan UDP data: %s", data)
                raw_str = data.decode("utf-8", errors="replace").strip()
                payload = self._parse_payload(raw_str)

                self.fps_app = int(self._parse_number(payload.get("fps_app"), 0))
                self.fps_app_min = int(self._parse_number(payload.get("fps_app_min"), -1))
                self.ft_app = self._parse_number(payload.get("ft_app"), 0.0)

                self.fps_out = int(self._parse_number(payload.get("fps_out"), 0))
                self.fps_out_min = int(self._parse_number(payload.get("fps_out_min"), -1))
                self.ft_out = self._parse_number(payload.get("ft_out"), 0.0)

                fg_raw = payload.get("fg_active")
                if fg_raw is not None:
                    if isinstance(fg_raw, str):
                        self.fg_active = fg_raw.lower() in ("true", "1")
                    else:
                        self.fg_active = bool(fg_raw)
                else:
                    # Robust fallback calculation matching layer logic
                    self.fg_active = (
                        (self.fps_out >= self.fps_app + 8 and self.fps_out >= int(self.fps_app * 1.35))
                        if self.fps_app > 0
                        else False
                    )

                self.last_update = time.time()
            except Exception as e:
                if self._running:
                    logger.warning("Error receiving Vulkan telemetry payload: %s", e)
                    time.sleep(0.05)

    def _check_timeout(self):
        if time.time() - self.last_update > 2.0:
            if self.fps_app != 0 or self.fps_out != 0:
                logger.debug("Vulkan telemetry timeout (> 2.0s without data). Resetting frame metrics to 0.")
            self.fps_app = 0
            self.fps_app_min = -1
            self.ft_app = 0.0

            self.fps_out = 0
            self.fps_out_min = -1
            self.ft_out = 0.0
            self.fg_active = False

    def get_telemetry(self) -> FrameTelemetry:
        self._check_timeout()
        return FrameTelemetry(
            fps_app=self.fps_app,
            fps_app_min=self.fps_app_min,
            ft_app=self.ft_app,
            fps_out=self.fps_out,
            fps_out_min=self.fps_out_min,
            ft_out=self.ft_out,
            fg_active=self.fg_active,
        )
