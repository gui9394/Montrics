import socket
import threading
import json
import os
import time
import logging
from .base_provider import FrameProvider, FrameTelemetry

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)


class VulkanFrameProvider(FrameProvider):
    """
    Provider that listens on a UDP socket for incoming telemetry from 
    the Vulkan Implicit Layer.
    """
    def __init__(self):
        self.fps = 0
        self.ft = 0.0
        self.last_update = time.time()
        self.port = self._bind_socket()
        self._save_port_to_layer_dir()
        
        # Start listener thread
        self.thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.thread.start()
        logging.info(f"[PcMon Daemon] Vulkan telemetry listener started on port {self.port}")
        
    def _bind_socket(self) -> int:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        
        port_file = os.path.expanduser("~/.config/PcMon/vulkan_layer_socket_port")
        target_port = 0
        if os.path.exists(port_file):
            try:
                with open(port_file, "r") as f:
                    target_port = int(f.read().strip())
            except Exception as e:
                logging.error(f"[PcMon Daemon] Error reading existing port: {e}")

        if target_port > 0:
            try:
                self.sock.bind(("127.0.0.1", target_port))
                logging.info(f"[PcMon Daemon] Successfully bound to existing port {target_port}")
                return target_port
            except OSError as e:
                logging.warning(f"[PcMon Daemon] Could not bind to existing port {target_port}, falling back to dynamic port: {e}")

        # Bind to port 0 to let OS choose an available port
        self.sock.bind(("127.0.0.1", 0))
        return self.sock.getsockname()[1]
        
    def _save_port_to_layer_dir(self):
        # Save port to user config directory and Steam flatpak config directory
        paths = [
            os.path.expanduser("~/.config/PcMon"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.config/PcMon")
        ]
        for config_dir in paths:
            os.makedirs(config_dir, exist_ok=True)
            port_file = os.path.join(config_dir, "vulkan_layer_socket_port")
            try:
                with open(port_file, "w") as f:
                    f.write(str(self.port))
                logging.info(f"[PcMon Daemon] Saved port {self.port} to {port_file}")
            except Exception as e:
                logging.error(f"[PcMon Daemon] Failed to save port to {port_file}: {e}")

    def _listen_loop(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(1024)
                payload = json.loads(data.decode('utf-8'))
                self.fps = payload.get("fps", 0)
                self.ft = payload.get("ft", 0.0)
                self.last_update = time.time()
                logging.info(f"[PcMon Daemon] Telemetry received from {addr}: {payload}")
            except Exception as e:
                logging.error(f"[PcMon Daemon] Error receiving telemetry: {e}")

    def _check_timeout(self):
        # If no data received for 2 seconds, reset to 0
        if time.time() - self.last_update > 2.0:
            self.fps = 0
            self.ft = 0.0

    def get_telemetry(self) -> FrameTelemetry:
        self._check_timeout()
        return FrameTelemetry(fps=self.fps, ft=self.ft)

