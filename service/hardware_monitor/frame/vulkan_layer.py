import json
import logging
import os
import socket
import threading
import time
from typing import Optional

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
            env_p = os.environ.get("MONTRICS_LAYER_PORT") or os.environ.get("PCMON_LAYER_PORT")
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

    def _listen_loop(self):
        logger.info("Entering Vulkan telemetry UDP receive loop.")
        while self._running:
            try:
                data, addr = self.sock.recvfrom(1024)
                if not data:
                    continue
                logger.debug("Received Vulkan UDP data: %s", data)
                payload = json.loads(data.decode("utf-8"))

                self.fps_app = payload.get("fps_app", 0)
                self.fps_app_min = payload.get("fps_app_min", -1)
                self.ft_app = payload.get("ft_app", 0.0)

                self.fps_out = payload.get("fps_out", 0)
                self.fps_out_min = payload.get("fps_out_min", -1)
                self.ft_out = payload.get("ft_out", 0.0)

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
            except Exception:
                if self._running:
                    logger.error("Error receiving Vulkan telemetry payload", exc_info=True)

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
