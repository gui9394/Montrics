import json
import logging
import os
import re
import socket
from typing import Any, Optional

from .core import FrameMonitor, FrameTelemetry

logger = logging.getLogger("hardware_monitor.frame.vulkan_layer")

DEFAULT_VULKAN_PORT = 9881


class VulkanFrameMonitor(FrameMonitor):
    """
    Provider síncrono que escuta um socket UDP em 127.0.0.1 (porta padrão 9881)
    por telemetria enviada pela Vulkan Implicit Layer. A porta pode ser
    customizada via construtor ou pela variável de ambiente MONTRICS_LAYER_PORT.

    Não cria threads, locks nem timers internos: `open()` vincula o socket,
    `receive_telemetry()` faz uma leitura com timeout de 0.5s e `close()`
    libera o socket.
    """

    def __init__(self, port: Optional[int] = None):
        if port is not None:
            self.port = int(port)
        else:
            env_p = os.environ.get("MONTRICS_LAYER_PORT")
            self.port = int(env_p) if env_p and env_p.isdigit() else DEFAULT_VULKAN_PORT

        self.sock: Optional[socket.socket] = None

    def open(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.settimeout(0.5)
        try:
            sock.bind(("127.0.0.1", self.port))
        except OSError:
            logger.error(
                "Could not bind to Vulkan UDP port %d", self.port, exc_info=True
            )
            try:
                sock.close()
            except OSError:
                pass
            self.sock = None
            return
        self.sock = sock
        logger.info("Vulkan telemetry listener bound to UDP port %d", self.port)

    def close(self) -> None:
        sock, self.sock = self.sock, None
        if sock is None:
            return
        try:
            sock.close()
        except OSError:
            pass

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

    @classmethod
    def parse_packet(cls, raw_str: str) -> FrameTelemetry:
        payload = cls._parse_payload(raw_str)

        fps_app = int(cls._parse_number(payload.get("fps_app"), 0))
        fps_app_min = max(0, int(cls._parse_number(payload.get("fps_app_min"), 0)))
        ft_app = cls._parse_number(payload.get("ft_app"), 0.0)

        fps_out = int(cls._parse_number(payload.get("fps_out"), 0))
        fps_out_min = max(0, int(cls._parse_number(payload.get("fps_out_min"), 0)))
        ft_out = cls._parse_number(payload.get("ft_out"), 0.0)

        fg_raw = payload.get("fg_active")
        if fg_raw is not None:
            if isinstance(fg_raw, str):
                fg_active = fg_raw.lower() in ("true", "1")
            else:
                fg_active = bool(fg_raw)
        else:
            # Robust fallback calculation matching layer logic
            fg_active = (
                (fps_out >= fps_app + 8 and fps_out >= int(fps_app * 1.35))
                if fps_app > 0
                else False
            )

        return FrameTelemetry(
            fps_app=fps_app,
            fps_app_min=fps_app_min,
            ft_app=ft_app,
            fps_out=fps_out,
            fps_out_min=fps_out_min,
            ft_out=ft_out,
            fg_active=fg_active,
        )

    def receive_telemetry(self) -> Optional[FrameTelemetry]:
        sock = self.sock
        if sock is None:
            return None
        try:
            data, _addr = sock.recvfrom(1024)
        except (socket.timeout, TimeoutError):
            return None
        except OSError:
            # Socket fechado concorrentemente por close(): encerra silenciosamente.
            return None
        if not data:
            return None
        raw_str = data.decode("utf-8", errors="replace").strip()
        try:
            return self.parse_packet(raw_str)
        except (json.JSONDecodeError, ValueError, TypeError, AttributeError) as e:
            logger.warning("Error receiving Vulkan telemetry payload: %s", e)
            return None

    def acquire(self) -> Optional[dict[str, Any]]:
        tel = self.receive_telemetry()
        if tel is None:
            return None
        return {
            "fps_app": tel.fps_app,
            "fps_app_min": tel.fps_app_min,
            "ft_app": round(tel.ft_app, 2),
            "fps_out": tel.fps_out,
            "fps_out_min": tel.fps_out_min,
            "ft_out": round(tel.ft_out, 2),
            "fg_active": tel.fg_active,
        }

    def zero_payload(self) -> dict[str, Any]:
        return {
            "fps_app": 0,
            "fps_app_min": 0,
            "ft_app": 0.0,
            "fps_out": 0,
            "fps_out_min": 0,
            "ft_out": 0.0,
            "fg_active": False,
        }
