import logging
import threading
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from .base import TelemetryProvider

logger = logging.getLogger("hardware_monitor.slots")


class MonitorSlot(ABC):
    """Interface uniforme de ciclo de vida e leitura para um monitor configurado."""

    def __init__(self, monitor_id: str, provider: TelemetryProvider):
        self.monitor_id = monitor_id
        self.provider = provider

    @abstractmethod
    def start(self) -> None:
        pass

    @abstractmethod
    def request_stop(self) -> None:
        pass

    @abstractmethod
    def join(self, timeout: float = 2.0) -> None:
        pass

    def stop(self, timeout: float = 2.0) -> None:
        self.request_stop()
        self.join(timeout=timeout)

    @abstractmethod
    def get_telemetry(self) -> Dict[str, Any]:
        pass


class PollingSlot(MonitorSlot):
    """
    Executa um provedor síncrono em thread daemon isolada (single-flight)
    e zera o snapshot caso ultrapasse `stale_timeout` sem amostra válida.
    """

    def __init__(
        self,
        monitor_id: str,
        provider: TelemetryProvider,
        poll_interval: float,
        stale_timeout: float,
    ):
        super().__init__(monitor_id, provider)
        self.poll_interval = max(0.01, float(poll_interval))
        self.stale_timeout = max(0.05, float(stale_timeout))
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._started_at: Optional[float] = None
        self._last_ok: Optional[float] = None
        self._is_stale = False
        self._latest_data: Dict[str, Any] = dict(self.provider.zero_payload())

    def start(self) -> None:
        if self._running and self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._running = True
        self._started_at = time.monotonic()
        self._thread = threading.Thread(
            target=self._poll_loop,
            name=f"MonitorSlot-{self.monitor_id}",
            daemon=True,
        )
        self._thread.start()

    def request_stop(self) -> None:
        self._running = False
        self._stop_event.set()

    def join(self, timeout: float = 2.0) -> None:
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _poll_loop(self) -> None:
        while self._running:
            try:
                sample = dict(self.provider.collect())
                now = time.monotonic()
                with self._lock:
                    self._latest_data = sample
                    self._last_ok = now
                    if self._is_stale:
                        self._is_stale = False
                        logger.info("Monitor '%s' recovered and resumed telemetry.", self.monitor_id)
            except Exception:
                logger.error(
                    "Error collecting telemetry in monitor '%s'",
                    self.monitor_id,
                    exc_info=True,
                )

            if self._stop_event.wait(self.poll_interval):
                break

    def get_telemetry(self) -> Dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            ref = self._last_ok if self._last_ok is not None else self._started_at
            if ref is not None and (now - ref) > self.stale_timeout:
                if not self._is_stale:
                    self._is_stale = True
                    logger.warning(
                        "Monitor '%s' exceeded stale_timeout (%.2fs); returning zeroed metrics.",
                        self.monitor_id,
                        self.stale_timeout,
                    )
                return dict(self.provider.zero_payload())
            return dict(self._latest_data)


class ListenerSlot(MonitorSlot):
    """
    Gerencia provedores orientados a eventos (ex.: VulkanFrameMonitor) sem thread
    de polling adicional e sem emitir WARNING de travamento por ausência de eventos.
    """

    def start(self) -> None:
        if hasattr(self.provider, "start"):
            self.provider.start()

    def request_stop(self) -> None:
        if hasattr(self.provider, "stop"):
            self.provider.stop()

    def join(self, timeout: float = 2.0) -> None:
        pass

    def get_telemetry(self) -> Dict[str, Any]:
        return dict(self.provider.collect())
