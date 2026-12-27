import json
import logging
import os
import struct
import serial
import threading
import time
from typing import Any, Dict, Optional, Tuple

try:
    import msgpack
except ImportError:
    msgpack = None

try:
    import yaml
except ImportError:
    yaml = None

from ..config.models import DaemonConfig
from ..hardware_monitor import HardwareMonitor

try:
    from .image_converter import process_layout_icons
    from .font_converter import process_layout_fonts
except ImportError:
    try:
        from ..device.image_converter import process_layout_icons
        from ..device.font_converter import process_layout_fonts
    except ImportError:
        process_layout_icons = None
        process_layout_fonts = None

logger = logging.getLogger(__name__)
MAGIC_HEADER = b"\xAA\x55"
MAX_FIRMWARE_RX_BYTES = 49152


def encode_frame(payload_dict: dict) -> bytes:
    """Empacota um dicionário em MessagePack com cabeçalho de 4 bytes (0xAA 0x55 + length uint16)."""
    packed = msgpack.packb(payload_dict, use_bin_type=True)
    length = len(packed)
    if length > 65535:
        raise ValueError(f"Frame payload length ({length} bytes) exceeds uint16 maximum (65535 bytes)")
    return MAGIC_HEADER + struct.pack(">H", length) + packed


def decode_frame(ser: serial.Serial, timeout: float = 1.0) -> dict:
    """Decodifica resposta da serial (frame MessagePack), ignorando ruído ou frames inválidos."""
    start_time = time.time()
    found_aa = False

    while time.time() - start_time < timeout:
        b = ser.read(1)
        if not b:
            continue

        if found_aa:
            if b == b"\x55":
                found_aa = False
                len_bytes = ser.read(2)
                if len(len_bytes) != 2:
                    continue
                length = struct.unpack(">H", len_bytes)[0]
                if length == 0 or length > MAX_FIRMWARE_RX_BYTES:
                    logger.debug("Ignoring invalid frame length from serial: %d", length)
                    continue
                payload_bytes = ser.read(length)
                if len(payload_bytes) != length or not msgpack:
                    continue
                try:
                    decoded = msgpack.unpackb(payload_bytes, raw=False)
                except (msgpack.exceptions.UnpackException, ValueError, TypeError) as exc:
                    logger.debug("Failed to unpack MessagePack frame from serial: %s", exc)
                    continue
                if isinstance(decoded, dict):
                    return decoded
                logger.debug("Ignoring non-dict MessagePack frame: %s", type(decoded).__name__)
                continue
            found_aa = (b == b"\xAA")
        else:
            found_aa = (b == b"\xAA")

    return {}


def layout_candidate_paths(layout_file: str) -> list[str]:
    """Caminhos consultados para achar o layout.yml, na mesma ordem do envio serial."""
    expanded_path = os.path.expanduser(layout_file)
    if os.path.isabs(expanded_path):
        return [expanded_path]

    normalized_layout_path = os.path.normpath(expanded_path)
    if normalized_layout_path == "layouts" or normalized_layout_path.startswith("layouts" + os.sep):
        return []

    daemon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    repo_dir = os.path.dirname(daemon_dir)
    from ..config.manager import resolve_config_path

    config_dir = os.path.dirname(resolve_config_path())
    candidate_paths = [
        os.path.abspath(expanded_path),
        os.path.join(config_dir, expanded_path),
        os.path.join(daemon_dir, expanded_path),
        os.path.join(repo_dir, expanded_path),
    ]
    candidates: list[str] = []
    seen: set[str] = set()
    for candidate in candidate_paths:
        candidate = os.path.abspath(candidate)
        if candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)
    return candidates


def resolve_layout_file(layout_file: str) -> Optional[str]:
    """Devolve o primeiro layout.yml que existe, ou None."""
    for candidate in layout_candidate_paths(layout_file):
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


class SerialDevice:
    def __init__(self, data_provider: HardwareMonitor, config: DaemonConfig):
        self.data_provider = data_provider
        self.config = config
        self.serial_port: Optional[serial.Serial] = None
        self.baud_rate = int(self.config.device.baud_rate)
        self.running = False
        self.device_poll_interval = float(self.config.device.poll_interval) / 1000.0
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

    def get_layout_payload(self) -> Dict[str, Any]:
        layout_path = self.config.device.layout_file or "device-layout/default_320x240/layout.yml"
        candidates = layout_candidate_paths(layout_path)
        resolved_file = resolve_layout_file(layout_path)

        if resolved_file:
            try:
                with open(resolved_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    data["type"] = "layout_config"
                    layout_dir = os.path.dirname(resolved_file)
                    if process_layout_icons:
                        data = process_layout_icons(data, layout_dir=layout_dir)
                    if process_layout_fonts:
                        data = process_layout_fonts(data, layout_dir=layout_dir)
                    logger.info("Loaded dynamic layout from %s with %d widgets", resolved_file, len(data.get("widgets", [])))
                    return data
            except Exception:
                logger.error("Failed to parse layout file %s", resolved_file, exc_info=True)

        logger.error(
            "Layout file not found. Consulted paths: %s. "
            "Download or copy the layout directory (for example, "
            "device-layout/default_320x240) to ~/.config/Montrics/ or another folder, "
            "then set device.layout_file in ~/.config/Montrics/config.yml.",
            candidates,
        )
        return {"type": "layout_config", "widgets": []}

    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(
                target=self._run_loop, name="SerialDeviceThread", daemon=True
            )
            self.thread.start()
            logger.info("SerialDevice thread started.")

    def stop(self):
        logger.info("Stopping SerialDevice...")
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.close()
                logger.info("Closed serial port connection.")
            except Exception:
                logger.error("Error closing serial port", exc_info=True)

    def _format_telemetry_payload(
        self, monitors: Dict[str, Dict[str, Any]], status: Dict[str, bool]
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = dict(monitors)
        payload["type"] = "data"
        payload["_status"] = status
        return payload

    def _connect_to_device(self) -> bool:
        port_path = (
            self.config.device.serial_port.strip()
            if self.config.device.serial_port
            else ""
        )

        if not port_path:
            logger.warning(
                "device.serial_port is not configured in config.yml. "
                "Please specify device.serial_port to connect to the display device."
            )
            return False

        logger.info("Attempting to connect to serial device on port: %s", port_path)
        try:
            ser = serial.Serial()
            ser.port = port_path
            ser.baudrate = self.baud_rate
            ser.timeout = 1
            ser.write_timeout = 1
            ser.dtr = False
            ser.rts = False
            ser.open()
            time.sleep(1.0)
            logger.info("Successfully connected to device on port %s", port_path)
            self.serial_port = ser
            return True
        except Exception as e:
            logger.error(
                "Could not connect to configured serial port '%s': %s", port_path, e
            )
            return False

    def _close_serial_port(self) -> None:
        if self.serial_port:
            try:
                self.serial_port.close()
            except Exception:
                pass
            self.serial_port = None

    @staticmethod
    def _is_valid_device_info(dev_info: Any) -> bool:
        return isinstance(dev_info, dict) and bool(dev_info) and dev_info.get("type") == "device_info"

    def _perform_handshake(self) -> Optional[Dict[str, Any]]:
        if not self.serial_port:
            return None

        search_frame = encode_frame({"type": "device_search", "device": "Montrics"})
        self.serial_port.write(search_frame)
        time.sleep(0.3)
        dev_info = decode_frame(self.serial_port, timeout=1.5)

        if not self._is_valid_device_info(dev_info) and self.serial_port.baudrate != 115200:
            logger.info(
                "No valid handshake response at %d bps. Attempting fallback handshake at 115200 bps...",
                self.serial_port.baudrate,
            )
            self.serial_port.baudrate = 115200
            time.sleep(0.3)
            self.serial_port.reset_input_buffer()
            self.serial_port.write(search_frame)
            time.sleep(0.3)
            dev_info = decode_frame(self.serial_port, timeout=1.5)
            if self._is_valid_device_info(dev_info):
                logger.info("Successfully established connection at 115200 bps (legacy compatibility).")

        if not self._is_valid_device_info(dev_info):
            return None

        logger.info("Device info: %s", dev_info)
        return dev_info

    def _send_rotation_config_if_needed(self, dev_info: Dict[str, Any]) -> None:
        desired_rotation = (self.config.device.screen_rotation or "").strip().lower()
        current_rotation = dev_info.get("screen", {}).get("rotation") if isinstance(dev_info.get("screen"), dict) else None
        if desired_rotation and current_rotation != desired_rotation:
            config_payload = {
                "type": "config",
                "screen": {"rotation": desired_rotation},
                "save": True,
            }
            self.serial_port.write(encode_frame(config_payload))
            logger.info("Sent screen rotation config '%s' to device", desired_rotation)
            time.sleep(0.2)
            cfg_ack = decode_frame(self.serial_port, timeout=1.0)
            if cfg_ack:
                logger.info("Config ACK from device: %s", cfg_ack)

    def _send_layout_config(self) -> bool:
        with self.lock:
            layout_payload = self.get_layout_payload()

        packed_layout = msgpack.packb(layout_payload, use_bin_type=True)
        payload_size = len(packed_layout)
        if payload_size > MAX_FIRMWARE_RX_BYTES:
            logger.error(
                "Layout payload size (%d bytes) exceeds firmware RX buffer limit (%d bytes). Aborting layout transmission.",
                payload_size,
                MAX_FIRMWARE_RX_BYTES,
            )
            return False

        layout_frame = MAGIC_HEADER + struct.pack(">H", payload_size) + packed_layout
        self.serial_port.write(layout_frame)
        logger.info(
            "Sent layout configuration to device on %s (%d bytes)",
            self.serial_port.port,
            len(layout_frame),
        )
        time.sleep(0.3)
        ack = decode_frame(self.serial_port, timeout=2.0)
        if ack:
            logger.info("Layout ACK from device: %s", ack)
        time.sleep(0.2)
        return True

    def _initialize_session(self) -> bool:
        try:
            dev_info = self._perform_handshake()
            if not dev_info:
                logger.warning(
                    "Handshake failed on %s: no valid device_info received. Closing port.",
                    self.serial_port.port if self.serial_port else "unknown",
                )
                self._close_serial_port()
                return False

            self._send_rotation_config_if_needed(dev_info)
            if not self._send_layout_config():
                self._close_serial_port()
                return False
            return True
        except Exception:
            logger.error(
                "Failed to perform handshake and send layout to device on %s",
                self.serial_port.port if self.serial_port else "unknown",
                exc_info=True,
            )
            self._close_serial_port()
            return False

    def _run_loop(self):
        logger.info("Entering SerialDevice worker loop.")
        while self.running:
            if not self.serial_port or not self.serial_port.is_open:
                connected = self._connect_to_device()
                if connected:
                    if not self._initialize_session():
                        time.sleep(3)
                        continue
                else:
                    logger.debug(
                        "Device connection unestablished. Retrying in 3 seconds..."
                    )
                    time.sleep(3)

            if self.serial_port and self.serial_port.is_open:
                try:
                    monitors, status = self.data_provider.snapshot()
                    if monitors:
                        payload_dict = self._format_telemetry_payload(monitors, status)
                        frame = encode_frame(payload_dict)
                        logger.debug("Writing telemetry frame to serial (%d bytes)", len(frame))
                        self.serial_port.write(frame)
                except Exception:
                    logger.error(
                        "Error writing telemetry to serial port", exc_info=True
                    )
                    self._close_serial_port()

            time.sleep(self.device_poll_interval)
        logger.info("Exited SerialDevice worker loop.")
