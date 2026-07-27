import serial
import serial.tools.list_ports
import json
import time
import threading
import logging
from typing import Dict, Any, Optional

from config.models import DaemonConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SerialManager:
    def __init__(self, data_provider, config: DaemonConfig):
        self.data_provider = data_provider
        self.config = config
        self.serial_port: Optional[serial.Serial] = None
        self.baud_rate = 115200
        self.running = False
        self.update_interval = float(self.config.update_interval) / 1000.0
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

    def get_device_config_payload(self) -> Dict[str, Any]:
        payload = self.config.to_dict()
        payload["type"] = "device_config"
        return payload

    def update_config(self, new_config: DaemonConfig):
        with self.lock:
            self.config = new_config
            self.update_interval = max(0.1, float(self.config.update_interval) / 1000.0)
            if self.serial_port and self.serial_port.is_open:
                try:
                    payload = json.dumps(self.get_device_config_payload()) + "\n"
                    self.serial_port.write(payload.encode('utf-8'))
                    logger.info("Sent updated config to device.")
                except Exception as e:
                    logger.error(f"Error sending config: {e}")


    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._run_loop, daemon=True)
            self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()

    def _discover_device(self) -> bool:
        ports = serial.tools.list_ports.comports()
        search_payload = json.dumps({"type": "device_search", "device": "PcMon"}) + "\n"
        
        for port in ports:
            try:
                # Avoid Bluetooth ports which can hang
                if "bluetooth" in port.device.lower() or "bth" in port.name.lower():
                    continue

                ser = serial.Serial(port.device, self.baud_rate, timeout=1)
                time.sleep(1.5) # Wait for ESP32 to reset if DTR is triggered
                
                ser.write(search_payload.encode('utf-8'))
                
                # Read lines for up to 1.5 seconds
                start_time = time.time()
                while time.time() - start_time < 1.5:
                    if ser.in_waiting:
                        line = ser.readline().decode('utf-8', errors='ignore').strip()
                        try:
                            resp = json.loads(line)
                            if resp.get("type") == "device_info" and resp.get("device") == "PcMon":
                                logger.info(f"Found PcMon device on {port.device}")
                                self.serial_port = ser
                                return True
                        except json.JSONDecodeError:
                            pass
                
                ser.close()
            except Exception:
                pass
        return False

    def _run_loop(self):
        while self.running:
            if not self.serial_port or not self.serial_port.is_open:
                logger.info("Searching for PcMon device...")
                found = self._discover_device()
                if found:
                    # Send initial config
                    with self.lock:
                        payload = json.dumps(self.get_device_config_payload()) + "\n"

                    try:
                        self.serial_port.write(payload.encode('utf-8'))
                        time.sleep(0.5)
                    except Exception as e:
                        logger.error(f"Failed to send initial config: {e}")
                        self.serial_port.close()
                        self.serial_port = None
                else:
                    time.sleep(3) # Wait before searching again
            
            if self.serial_port and self.serial_port.is_open:
                try:
                    data = self.data_provider.get_telemetry()
                    payload = json.dumps(data) + "\n"
                    self.serial_port.write(payload.encode('utf-8'))
                except Exception as e:
                    logger.error(f"Serial write error: {e}")
                    self.serial_port.close()
                    self.serial_port = None
            
            time.sleep(self.update_interval)
