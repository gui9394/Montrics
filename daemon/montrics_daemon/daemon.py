import datetime
import logging
import signal
import sys
import time

from .config import ConfigManager
from .device import SerialDevice
from .hardware_monitor import HardwareMonitor


class ISO8601Formatter(logging.Formatter):
    """
    Custom Formatter that outputs timestamps in ISO 8601 format with local timezone.
    Example: 2026-08-04T08:02:56.436-03:00
    """

    def formatTime(self, record, datefmt=None):
        dt = datetime.datetime.fromtimestamp(record.created).astimezone()
        return dt.isoformat(timespec="milliseconds")


LOG_FORMAT = "%(asctime)s %(levelname)-7s %(threadName)-25s %(name)-50s %(message)s"

handler = logging.StreamHandler()
handler.setFormatter(ISO8601Formatter(LOG_FORMAT))

root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
root_logger.addHandler(handler)

logger = logging.getLogger("main")


def main():
    logger.info("Starting Montrics Daemon...")
    config_manager = ConfigManager()
    config = config_manager.load()

    hardware_monitor = HardwareMonitor(config)
    device_manager = SerialDevice(hardware_monitor, config)

    def signal_handler(sig, frame):
        logger.info("Shutdown signal received. Stopping daemon...")
        device_manager.stop()
        hardware_monitor.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    hardware_monitor.start()
    device_manager.start()
    logger.info("Montrics Daemon running. Press Ctrl+C to exit.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        signal_handler(None, None)


if __name__ == "__main__":
    main()

