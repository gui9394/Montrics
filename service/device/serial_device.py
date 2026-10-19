import json
import logging
import serial
import threading
import time
from typing import Any, Dict, Optional, Tuple, Union

from config.models import DaemonConfig
from hardware_monitor import CpuTelemetry, FrameTelemetry, GpuTelemetry, HardwareMonitor

logger = logging.getLogger(__name__)


class SerialDevice:
    def __init__(self, data_provider: HardwareMonitor, config: DaemonConfig):
        self.data_provider = data_provider
        self.config = config
        self.serial_port: Optional[serial.Serial] = None
        self.baud_rate = 115200
        self.running = False
        self.device_poll_interval = float(self.config.device_poll_interval) / 1000.0
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

    def get_device_config_payload(self) -> Dict[str, Any]:
        payload = self.config.to_dict()
        payload["type"] = "device_config"
        return payload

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
            ser = serial.Serial(port_path, self.baud_rate, timeout=1)
            time.sleep(1.5)  # Wait for ESP32 to settle if DTR line reset was triggered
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
                    with self.lock:
                        payload = json.dumps(self.get_device_config_payload()) + "\n"

                    try:
                        self.serial_port.write(payload.encode("utf-8"))
                        logger.info(
                            "Sent initial configuration to device on %s",
                            self.serial_port.port,
                        )
                        time.sleep(0.5)
                    except Exception:
                        logger.error(
                            "Failed to send initial config to device on %s",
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
                        payload = json.dumps(payload_dict) + "\n"
                        logger.debug("Writing telemetry to serial: %s", payload.strip())
                        self.serial_port.write(payload.encode("utf-8"))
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
