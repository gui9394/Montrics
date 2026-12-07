import json
import logging
import os
import struct
import serial
import threading
import time
from typing import Any, Dict, Optional, Tuple, Union

try:
    import msgpack
except ImportError:
    msgpack = None

try:
    import yaml
except ImportError:
    yaml = None

from config.models import DaemonConfig
from hardware_monitor import CpuTelemetry, FrameTelemetry, GpuTelemetry, HardwareMonitor

try:
    from .image_converter import process_layout_icons
    from .font_converter import process_layout_fonts
except ImportError:
    try:
        from device.image_converter import process_layout_icons
        from device.font_converter import process_layout_fonts
    except ImportError:
        process_layout_icons = None
        process_layout_fonts = None

logger = logging.getLogger(__name__)
MAGIC_HEADER = b"\xAA\x55"


def encode_frame(payload_dict: dict) -> bytes:
    """Empacota um dicionário em MessagePack com cabeçalho de 4 bytes (0xAA 0x55 + length uint16)."""
    packed = msgpack.packb(payload_dict, use_bin_type=True)
    length = len(packed)
    return MAGIC_HEADER + struct.pack(">H", length) + packed


def decode_frame(ser: serial.Serial, timeout: float = 1.0) -> dict:
    """Decodifica resposta da serial (frame MessagePack)."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        b1 = ser.read(1)
        if not b1:
            continue

        if b1 == b"\xAA":
            b2 = ser.read(1)
            if b2 == b"\x55":
                len_bytes = ser.read(2)
                if len(len_bytes) == 2:
                    length = struct.unpack(">H", len_bytes)[0]
                    payload_bytes = ser.read(length)
                    if len(payload_bytes) == length and msgpack:
                        return msgpack.unpackb(payload_bytes, raw=False)
    return {}


class SerialDevice:
    def __init__(self, data_provider: HardwareMonitor, config: DaemonConfig):
        self.data_provider = data_provider
        self.config = config
        self.serial_port: Optional[serial.Serial] = None
        self.baud_rate = getattr(self.config, "device_baud_rate", 460800)
        self.running = False
        self.device_poll_interval = float(self.config.device_poll_interval) / 1000.0
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

    def get_layout_payload(self) -> Dict[str, Any]:
        layout_path = getattr(self.config, "layout_file", "layouts/default_320x240/layout.yml")
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        candidates = [
            layout_path,
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), layout_path),
            os.path.join(root_dir, layout_path),
        ]

        resolved_file = None
        for p in candidates:
            if os.path.isfile(p):
                resolved_file = os.path.abspath(p)
                break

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

        logger.error("Layout file not found at candidates: %s. Please specify direct path to layout.yml", candidates)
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

    def _convert_temp(self, temp_c: int) -> int:
        unit = (self.config.temp_unit or "C").upper().strip()
        if unit in ("F", "°F", "FAHRENHEIT"):
            return round(temp_c * 9 / 5 + 32)
        elif unit in ("K", "KELVIN"):
            return round(temp_c + 273.15)
        return temp_c

    def _convert_freq(self, freq_mhz: int) -> Union[float, int]:
        unit = (self.config.freq_unit or "MHz").strip()
        if unit.lower() == "ghz":
            return round(freq_mhz / 1000.0, 2)
        return freq_mhz

    def _convert_mem(self, mem_bytes: int) -> float:
        unit = (self.config.mem_unit or "GB").upper().strip()
        if unit == "MB":
            return round(mem_bytes / (1024**2), 1)
        return round(mem_bytes / (1024**3), 1)

    def _format_telemetry_payload(
        self, telemetry_tuple: Tuple[CpuTelemetry, GpuTelemetry, FrameTelemetry]
    ) -> Dict[str, Any]:
        cpu, gpu, frame = telemetry_tuple
        return {
            "type": "data",
            "cpu_use": cpu.cpu_use,
            "cpu_clock": self._convert_freq(cpu.cpu_clock),
            "cpu_temp": self._convert_temp(cpu.cpu_temp),
            "ram_use": self._convert_mem(cpu.ram_bytes),
            "gpu_use": gpu.gpu_use,
            "gpu_clock": self._convert_freq(gpu.gpu_clock),
            "gpu_temp": self._convert_temp(gpu.gpu_temp),
            "vram_use": self._convert_mem(gpu.vram_bytes),
            "fps_app": frame.fps_app,
            "fps_app_min": frame.fps_app_min,
            "ft_app": round(frame.ft_app, 2),
            "fps_out": frame.fps_out,
            "fps_out_min": frame.fps_out_min,
            "ft_out": round(frame.ft_out, 2),
            "fg_active": frame.fg_active,
        }

    def _connect_to_device(self) -> bool:
        port_path = (
            self.config.device_serial_port.strip()
            if self.config.device_serial_port
            else ""
        )

        if not port_path:
            logger.warning(
                "device_serial_port is not configured in config.toml. "
                "Please specify device_serial_port to connect to the display device."
            )
            return False

        logger.info("Attempting to connect to serial device on port: %s", port_path)
        try:
            ser = serial.Serial()
            ser.port = port_path
            ser.baudrate = self.baud_rate
            ser.timeout = 1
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

    def _run_loop(self):
        logger.info("Entering SerialDevice worker loop.")
        while self.running:
            if not self.serial_port or not self.serial_port.is_open:
                connected = self._connect_to_device()
                if connected:
                    try:
                        # 1. Handshake / Busca de Dispositivo com fallback de baud rate
                        self.serial_port.write(encode_frame({"type": "device_search", "device": "Montrics"}))
                        time.sleep(0.3)
                        dev_info = decode_frame(self.serial_port, timeout=1.5)

                        # Se não responder na taxa primária e a taxa for diferente de 115200, tenta fallback para 115200 bps
                        if not dev_info and self.serial_port.baudrate != 115200:
                            logger.info(
                                "No response at %d bps. Attempting fallback handshake at 115200 bps...",
                                self.serial_port.baudrate
                            )
                            self.serial_port.baudrate = 115200
                            time.sleep(0.3)
                            self.serial_port.reset_input_buffer()
                            self.serial_port.write(encode_frame({"type": "device_search", "device": "Montrics"}))
                            time.sleep(0.3)
                            dev_info = decode_frame(self.serial_port, timeout=1.5)
                            if dev_info:
                                logger.info("Successfully established connection at 115200 bps (legacy compatibility).")

                        if dev_info:
                            logger.info("Device info: %s", dev_info)

                        # Se houver rotação de tela configurada e diferir do dispositivo, envia configuração
                        desired_rotation = (getattr(self.config, "screen_rotation", "") or "").strip().lower()
                        if desired_rotation and dev_info.get("screen", {}).get("rotation") != desired_rotation:
                            config_payload = {
                                "type": "config",
                                "screen": {
                                    "rotation": desired_rotation
                                },
                                "save": True
                            }
                            self.serial_port.write(encode_frame(config_payload))
                            logger.info("Sent screen rotation config '%s' to device", desired_rotation)
                            time.sleep(0.2)
                            cfg_ack = decode_frame(self.serial_port, timeout=1.0)
                            if cfg_ack:
                                logger.info("Config ACK from device: %s", cfg_ack)

                        # 2. Envio do layout dinâmico completo em MessagePack
                        with self.lock:
                            layout_frame = encode_frame(self.get_layout_payload())

                        self.serial_port.write(layout_frame)
                        logger.info("Sent layout configuration to device on %s (%d bytes)", self.serial_port.port, len(layout_frame))
                        time.sleep(0.3)
                        ack = decode_frame(self.serial_port, timeout=2.0)
                        if ack:
                            logger.info("Layout ACK from device: %s", ack)
                        time.sleep(0.2)
                    except Exception:
                        logger.error(
                            "Failed to perform handshake and send layout to device on %s",
                            self.serial_port.port,
                            exc_info=True,
                        )
                        if self.serial_port:
                            try:
                                self.serial_port.close()
                            except Exception:
                                pass
                        self.serial_port = None
                else:
                    logger.debug(
                        "Device connection unestablished. Retrying in 3 seconds..."
                    )
                    time.sleep(3)

            if self.serial_port and self.serial_port.is_open:
                try:
                    raw_telemetry = self.data_provider.get_telemetry()
                    if raw_telemetry:
                        payload_dict = self._format_telemetry_payload(raw_telemetry)
                        frame = encode_frame(payload_dict)
                        logger.debug("Writing telemetry frame to serial (%d bytes)", len(frame))
                        self.serial_port.write(frame)
                except Exception:
                    logger.error(
                        "Error writing telemetry to serial port", exc_info=True
                    )
                    if self.serial_port:
                        try:
                            self.serial_port.close()
                        except Exception:
                            pass
                    self.serial_port = None

            time.sleep(self.device_poll_interval)
        logger.info("Exited SerialDevice worker loop.")
