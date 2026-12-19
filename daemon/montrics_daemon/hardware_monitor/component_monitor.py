import logging
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple

from .base import TelemetryProvider

logger = logging.getLogger("montrics_daemon.hardware_monitor.component_monitor")


@dataclass(frozen=True)
class ComponentPolicy:
    """Política de execução de um ComponentMonitor."""

    acquire_pause: float = 0.0
    expiry_timeout: float = 2.0
    log_expiry: bool = False


class ComponentMonitor:
    """Executa um TelemetryProvider em thread daemon isolada e publica snapshots thread-safe."""

    def __init__(
        self,
        monitor_id: str,
        provider: TelemetryProvider,
        policy: ComponentPolicy,
    ):
        self.monitor_id = monitor_id
        self.provider = provider
        self.policy = policy
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._zero: Dict[str, Any] = provider.schema()
        self._latest_data: Dict[str, Any] = dict(self._zero)
        self._last_ok = time.monotonic()
        self._is_stale = False
        self._has_sample = False

    @classmethod
    def polling(
        cls,
        monitor_id: str,
        provider: TelemetryProvider,
        poll_interval: float,
        stale_timeout: float,
    ) -> "ComponentMonitor":
        """Fonte de polling: pausa entre aquisições e WARNING único em stale."""
        return cls(
            monitor_id,
            provider,
            ComponentPolicy(
                acquire_pause=max(0.01, float(poll_interval)),
                expiry_timeout=max(0.05, float(stale_timeout)),
                log_expiry=True,
            ),
        )

    @classmethod
    def listening(
        cls,
        monitor_id: str,
        provider: TelemetryProvider,
        idle_timeout: float = 2.0,
    ) -> "ComponentMonitor":
        """Fonte de eventos bloqueante: sem pausa e reset silencioso por inatividade."""
        return cls(
            monitor_id,
            provider,
            ComponentPolicy(
                acquire_pause=0.0,
                expiry_timeout=max(0.0, float(idle_timeout)),
                log_expiry=False,
            ),
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.provider.open()
        self._stop_event.clear()
        self._running = True
        self._last_ok = time.monotonic()
        self._is_stale = False
        self._thread = threading.Thread(
            target=self._loop,
            name=f"ComponentMonitor[{self.monitor_id}]",
            daemon=True,
        )
        self._thread.start()

    def request_stop(self) -> None:
        self._running = False
        self._stop_event.set()
        self.provider.close()

    def join(self, timeout: float = 2.0) -> None:
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def stop(self, timeout: float = 2.0) -> None:
        self.request_stop()
        self.join(timeout=timeout)

    def _loop(self) -> None:
        while self._running:
            try:
                sample = self.provider.read()
            except Exception:
                if not self._running:
                    break
                logger.error(
                    "Error reading telemetry in monitor '%s'",
                    self.monitor_id,
                    exc_info=True,
                )
                if self._stop_event.wait(max(self.policy.acquire_pause, 0.05)):
                    break
                continue
            if sample is not None:
                data = asdict(sample)
                with self._lock:
                    self._latest_data = dict(data)
                    self._last_ok = time.monotonic()
                    self._has_sample = True
            if self.policy.acquire_pause > 0 and self._stop_event.wait(
                self.policy.acquire_pause
            ):
                break

    def get_snapshot(self) -> Tuple[Dict[str, Any], bool]:
        """Retorna (payload, disponível), com payload canônico zerado quando indisponível."""
        now = time.monotonic()
        with self._lock:
            expired = now - self._last_ok > self.policy.expiry_timeout
            if expired or not self._has_sample:
                if expired and not self._is_stale:
                    self._is_stale = True
                    if self.policy.log_expiry:
                        logger.warning(
                            "Monitor '%s' exceeded expiry_timeout (%.2fs); returning zeroed metrics.",
                            self.monitor_id,
                            self.policy.expiry_timeout,
                        )
                return dict(self._zero), False
            if self._is_stale:
                self._is_stale = False
                if self.policy.log_expiry:
                    logger.info(
                        "Monitor '%s' recovered and resumed telemetry.",
                        self.monitor_id,
                    )
            return dict(self._latest_data), True

    def get_telemetry(self) -> Dict[str, Any]:
        return self.get_snapshot()[0]
