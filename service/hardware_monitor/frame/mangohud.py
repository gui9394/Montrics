import glob
import json
import logging
import os
import socket
import threading
import time
from typing import Optional

from .core import FrameMonitor, FrameTelemetry

logger = logging.getLogger("hardware_monitor.frame.mangohud")


class MangoHudFrameMonitor(FrameMonitor):
    """
    Frame monitor provider that reads metrics from MangoHud.
    Supports reading from MangoHud Unix domain sockets (/tmp/mangohud*)
    and tailing active MangoHud CSV log files (/tmp/MangoHud_*.csv).
    """

    def __init__(self, socket_path: Optional[str] = None):
        self.fps_app = 0
        self.fps_app_min = -1
        self.ft_app = 0.0

        self.fps_out = 0
        self.fps_out_min = -1
        self.ft_out = 0.0
        self.fg_active = False

        self.last_update = time.time()
        self._lock = threading.Lock()
        self.custom_socket_path = socket_path

        self._running = True
        self.thread = threading.Thread(
            target=self._monitor_loop, name="MangoHudListenerThread", daemon=True
        )
        self.thread.start()
        logger.info("Initialized MangoHudFrameMonitor telemetry provider.")

    def stop(self):
        self._running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)

    def _find_mango_socket(self) -> Optional[str]:
        if self.custom_socket_path and os.path.exists(self.custom_socket_path) and not os.path.isdir(self.custom_socket_path):
            return self.custom_socket_path

        xdg_runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")

        search_patterns = [
            "/tmp/mangohud_dir/*",
            "/tmp/mangohud*",
            "/tmp/mangohud/*",
            os.path.join(xdg_runtime, "mangohud*"),
            os.path.join(xdg_runtime, "mangohud", "*"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/tmp/mangohud*"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/config/MangoHud/mangohud*"),
        ]

        for pattern in search_patterns:
            matches = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
            for path in matches:
                if os.path.exists(path) and not os.path.isdir(path):
                    return path
        return None

    def _read_from_socket(self, sock_path: str) -> bool:
        """
        Attempt to query or read metrics from a MangoHud Unix domain socket.
        Returns True if successful data was retrieved and updated.
        """
        client = None
        try:
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.settimeout(1.0)
            client.connect(sock_path)

            # Send command to fetch metrics if required
            try:
                client.sendall(b"fps\n")
            except Exception:
                pass

            data = client.recv(1024)
            if not data:
                return False

            raw_str = data.decode("utf-8", errors="ignore").strip()
            if not raw_str:
                return False

            # Case A: JSON format payload
            if raw_str.startswith("{") and raw_str.endswith("}"):
                payload = json.loads(raw_str)
                fps = int(payload.get("fps", payload.get("fps_app", 0)))
                ft = float(payload.get("frametime", payload.get("ft_app", 0.0)))
                fps_min = int(payload.get("fps_min", payload.get("fps_app_min", -1)))
                self._update_metrics(fps_app=fps, ft_app=ft, fps_app_min=fps_min)
                return True

            # Case B: Plain text numeric FPS output (e.g. "60" or "60.5")
            try:
                val = float(raw_str.split()[0])
                fps = int(val)
                ft = (1000.0 / val) if val > 0 else 0.0
                self._update_metrics(fps_app=fps, ft_app=ft)
                return True
            except (ValueError, IndexError):
                pass

        except Exception as e:
            logger.debug("Socket read failed on %s: %s", sock_path, e)
        finally:
            if client:
                try:
                    client.close()
                except Exception:
                    pass

        return False

    def _tail_csv_log(self) -> bool:
        """
        Attempt to read the latest MangoHud CSV log file if enabled by user (output_folder).
        """
        search_paths = (
            glob.glob("/tmp/MangoHud_*.csv") + glob.glob("/tmp/mangohud_dir/*.csv")
        )
        csv_files = sorted(search_paths, key=os.path.getmtime, reverse=True)
        if not csv_files:
            return False

        latest_csv = csv_files[0]
        try:
            with open(latest_csv, "r", encoding="utf-8", errors="ignore") as f:
                lines = [line.strip() for line in f.readlines() if line.strip()]
                if len(lines) < 2:
                    return False

                # Find the metrics header line (the line containing 'fps')
                header_idx = -1
                for idx, line in enumerate(lines):
                    tokens = [t.strip().lower() for t in line.split(",")]
                    if "fps" in tokens:
                        header_idx = idx
                        break

                if header_idx == -1 or header_idx >= len(lines) - 1:
                    return False

                header = [t.strip().lower() for t in lines[header_idx].split(",")]
                last_line = [v.strip() for v in lines[-1].split(",")]

                if len(last_line) != len(header):
                    return False

                data_map = dict(zip(header, last_line))

                fps = 0
                ft = 0.0

                if "fps" in data_map:
                    try:
                        fps = int(float(data_map["fps"]))
                    except ValueError:
                        pass

                if "frametime" in data_map:
                    try:
                        ft = float(data_map["frametime"])
                    except ValueError:
                        pass
                elif fps > 0:
                    ft = 1000.0 / fps

                if fps > 0 or ft > 0:
                    self._update_metrics(fps_app=fps, ft_app=ft)
                    return True
        except Exception as e:
            logger.debug("CSV log tail failed on %s: %s", latest_csv, e)

        return False

    def _update_metrics(
        self,
        fps_app: int = 0,
        ft_app: float = 0.0,
        fps_app_min: int = -1,
        fps_out: int = 0,
        ft_out: float = 0.0,
        fps_out_min: int = -1,
        fg_active: bool = False,
    ):
        with self._lock:
            self.fps_app = fps_app
            self.ft_app = ft_app
            self.fps_app_min = fps_app_min

            # If fps_out is not separately provided, default to fps_app
            self.fps_out = fps_out if fps_out > 0 else fps_app
            self.ft_out = ft_out if ft_out > 0.0 else ft_app
            self.fps_out_min = fps_out_min if fps_out_min >= 0 else fps_app_min
            self.fg_active = fg_active

            self.last_update = time.time()

    def _monitor_loop(self):
        logger.info("MangoHud telemetry background monitor loop started.")
        while self._running:
            got_data = False

            # Step 1: Try reading from MangoHud IPC Socket
            sock_path = self._find_mango_socket()
            if sock_path:
                got_data = self._read_from_socket(sock_path)

            # Step 2: Fallback to reading from active MangoHud CSV log
            if not got_data:
                got_data = self._tail_csv_log()

            time.sleep(0.5)

    def _check_timeout_locked(self):
        if time.time() - self.last_update > 2.0:
            if self.fps_app != 0 or self.fps_out != 0:
                logger.debug("MangoHud telemetry timeout (> 2.0s without data). Resetting frame metrics to 0.")
            self.fps_app = 0
            self.fps_app_min = -1
            self.ft_app = 0.0

            self.fps_out = 0
            self.fps_out_min = -1
            self.ft_out = 0.0
            self.fg_active = False

    def _check_timeout(self):
        with self._lock:
            self._check_timeout_locked()

    def get_telemetry(self) -> FrameTelemetry:
        with self._lock:
            self._check_timeout_locked()
            return FrameTelemetry(
                fps_app=self.fps_app,
                fps_app_min=self.fps_app_min,
                ft_app=self.ft_app,
                fps_out=self.fps_out,
                fps_out_min=self.fps_out_min,
                ft_out=self.ft_out,
                fg_active=self.fg_active,
            )
