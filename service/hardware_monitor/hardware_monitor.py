import logging
import threading
import time
from typing import Optional, Tuple

from config.models import DaemonConfig

from .cpu.core import CpuMonitor, CpuTelemetry
from .frame.core import FrameMonitor, FrameTelemetry
from .frame.mangohud import MangoHudFrameMonitor
from .frame.vulkan_layer import VulkanFrameMonitor
from .gpu.core import GpuMonitor, GpuTelemetry

logger = logging.getLogger("hardware_monitor")


class HardwareMonitor:
    """
    Composite provider that aggregates raw data from CPU, GPU, and Frame providers
    in a dedicated background polling thread.
    """

    def __init__(
        self,
        config: DaemonConfig,
        frame_monitor: Optional[FrameMonitor] = None,
    ):
        self.config = config
        self.cpu = CpuMonitor()
        self.gpu = GpuMonitor(config)
        self.frame = frame_monitor or self._create_frame_monitor()
        logger.info("Initialized HardwareMonitor with %s", self.frame.__class__.__name__)

        self.poll_interval = float(self.config.hardware_poll_interval) / 1000.0

        self._latest_telemetry: Optional[
            Tuple[CpuTelemetry, GpuTelemetry, FrameTelemetry]
        ] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        logger.info("Initialized HardwareMonitor composite provider (hardware_poll_interval=%.2fs).", self.poll_interval)

    def _create_frame_monitor(self) -> FrameMonitor:
        source = (getattr(self.config, "frame_source", "vulkan") or "vulkan").strip().lower()
        if source == "mangohud":
            return MangoHudFrameMonitor()
        if source != "vulkan":
            logger.warning("Unknown frame_source '%s'. Falling back to 'vulkan'.", source)
        return VulkanFrameMonitor()

    def start(self):
        if not self._running:
            self._running = True
            self._thread = threading.Thread(
                target=self._poll_loop, name="HardwareMonitorThread", daemon=True
            )
            self._thread.start()
            logger.info("HardwareMonitor polling thread started.")

    def stop(self):
        logger.info("Stopping HardwareMonitor polling thread...")
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if hasattr(self.frame, "stop"):
            self.frame.stop()

    def _fetch_telemetry(self) -> Tuple[CpuTelemetry, GpuTelemetry, FrameTelemetry]:
        return (
            self.cpu.get_telemetry(),
            self.gpu.get_telemetry(),
            self.frame.get_telemetry(),
        )

    def _poll_loop(self):
        logger.info("Entering HardwareMonitor polling loop.")
        while self._running:
            try:
                data = self._fetch_telemetry()
                with self._lock:
                    self._latest_telemetry = data
            except Exception:
                logger.error(
                    "Error collecting telemetry in HardwareMonitor poll loop",
                    exc_info=True,
                )

            time.sleep(self.poll_interval)
        logger.info("Exited HardwareMonitor polling loop.")

    def get_telemetry(
        self,
    ) -> Optional[Tuple[CpuTelemetry, GpuTelemetry, FrameTelemetry]]:
        with self._lock:
            return self._latest_telemetry
