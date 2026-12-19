import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from montrics_daemon.config.models import DaemonConfig, HardwareConfig
from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.hardware_monitor import HardwareMonitor, ComponentRegistry
from montrics_daemon.hardware_monitor.component_monitor import ComponentMonitor

@dataclass(frozen=True)
class _FakeTelemetry:
    use: int = 0


class _FakeProvider(TelemetryProvider):
    def __init__(self, value: int):
        super().__init__(_FakeTelemetry)
        self.value = value
        self.calls = 0

    def read(self) -> Optional[_FakeTelemetry]:
        self.calls += 1
        return _FakeTelemetry(use=self.value)


class _BlockingProvider(TelemetryProvider):
    def __init__(self, unblock_event: threading.Event):
        super().__init__(_FakeTelemetry)
        self.unblock_event = unblock_event
        self.active_calls = 0
        self.max_concurrent_calls = 0
        self._guard = threading.Lock()

    def read(self) -> Optional[_FakeTelemetry]:
        with self._guard:
            self.active_calls += 1
            self.max_concurrent_calls = max(self.max_concurrent_calls, self.active_calls)
        try:
            self.unblock_event.wait(timeout=2.0)
            return _FakeTelemetry(use=77)
        finally:
            with self._guard:
                self.active_calls -= 1


def test_polling_component_stale_timeout_zeroes_only_blocked_monitor_and_recovers(caplog):
    unblock = threading.Event()
    blocked_provider = _BlockingProvider(unblock)
    healthy_provider = _FakeProvider(42)

    cfg = DaemonConfig(
        hardware=HardwareConfig(poll_interval=20, stale_timeout=120),
        monitors={"healthy": {"type": "cpu"}, "blocked": {"type": "gpu"}},
    )
    components = {
        "healthy": ComponentMonitor.polling("healthy", healthy_provider, poll_interval=0.02, stale_timeout=0.12),
        "blocked": ComponentMonitor.polling("blocked", blocked_provider, poll_interval=0.02, stale_timeout=0.12),
    }

    hw = HardwareMonitor(cfg, components=components)
    with caplog.at_level(logging.INFO, logger="montrics_daemon.hardware_monitor.component_monitor"):
        hw.start()
        try:
            # Wait past stale_timeout while blocked_provider is still stuck
            time.sleep(0.22)
            tel_while_blocked = hw.get_telemetry()
            assert tel_while_blocked["healthy"] == {"use": 42}
            assert tel_while_blocked["blocked"] == {"use": 0}
            assert blocked_provider.max_concurrent_calls == 1

            # Calling get_telemetry repeatedly while stale should not spam WARNING
            hw.get_telemetry()
            stale_warnings = [
                r for r in caplog.records if r.levelno == logging.WARNING and "blocked" in r.message
            ]
            assert len(stale_warnings) == 1

            # Unblock and verify recovery
            unblock.set()
            time.sleep(0.08)
            tel_recovered = hw.get_telemetry()
            assert tel_recovered["blocked"] == {"use": 77}
            recovered_infos = [
                r for r in caplog.records if r.levelno == logging.INFO and "recovered" in r.message
            ]
            assert len(recovered_infos) == 1
        finally:
            unblock.set()
            hw.stop()


def test_component_registry_builds_multiple_instances_with_distinct_ids():
    registry = ComponentRegistry(
        builders={
            "fake": lambda mid, cfg, hw: ComponentMonitor.polling(
                mid,
                _FakeProvider(cfg.get("v", 1)),
                poll_interval=0.02,
                stale_timeout=1.0,
            )
        }
    )
    cfg = DaemonConfig(
        monitors={
            "gpu0": {"type": "fake", "v": 10},
            "gpu1": {"type": "fake", "v": 20},
        }
    )

    hw = HardwareMonitor(cfg, registry=registry)
    hw.start()
    try:
        time.sleep(0.06)
        snap = hw.get_telemetry()
        assert snap == {"gpu0": {"use": 10}, "gpu1": {"use": 20}}
    finally:
        hw.stop()


class _FakeListenerProvider(TelemetryProvider):
    """Provedor de eventos controlável para exercitar `ComponentMonitor`."""

    def __init__(
        self,
        gate: Optional[threading.Event] = None,
    ):
        super().__init__(_FakeTelemetry)
        self._queue: "queue.Queue[_FakeTelemetry]" = queue.Queue()
        self._lock = threading.Lock()
        self._gate = gate
        self._raise_next: Optional[BaseException] = None
        self._raise_when_closed = False
        self._closed = threading.Event()
        self.opened = 0
        self.closed = 0
        self.receive_calls = 0
        self.closed_raises = 0

    def open(self) -> None:
        with self._lock:
            self.opened += 1

    def close(self) -> None:
        with self._lock:
            self.closed += 1
        self._closed.set()

    def push(self, sample: _FakeTelemetry) -> None:
        self._queue.put(sample)

    def fail_next(self, exc: BaseException) -> None:
        with self._lock:
            self._raise_next = exc

    def fail_when_closed(self) -> None:
        with self._lock:
            self._raise_when_closed = True

    def read(self) -> Optional[_FakeTelemetry]:
        with self._lock:
            self.receive_calls += 1
            exc, self._raise_next = self._raise_next, None
            gate = self._gate
        if gate is not None:
            gate.wait(timeout=5.0)
        if exc is not None:
            raise exc
        with self._lock:
            raise_when_closed = self._raise_when_closed
        if raise_when_closed and self._closed.is_set():
            with self._lock:
                self.closed_raises += 1
            raise RuntimeError("receive after close")
        try:
            return self._queue.get(timeout=0.05)
        except queue.Empty:
            return None


def _wait_until(pred, timeout: float = 1.0, interval: float = 0.01) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(interval)
    return pred()


def test_listener_component_start_opens_provider_and_publishes_samples():
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("listener-start", provider)
    try:
        component.start()
        assert provider.opened == 1

        thread = component._thread
        assert thread is not None
        assert thread.name == "ComponentMonitor[listener-start]"
        assert thread.daemon is True

        assert component.get_telemetry() == {"use": 0}
        provider.push(_FakeTelemetry(use=41))
        assert _wait_until(lambda: component.get_telemetry() == {"use": 41})

        provider.push(_FakeTelemetry(use=42))
        assert _wait_until(lambda: component.get_telemetry() == {"use": 42})
    finally:
        component.stop()


def test_listener_component_idle_timeout_zeroes_without_warning_and_recovers(caplog):
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("listener-idle", provider, idle_timeout=0.15)
    try:
        with caplog.at_level(logging.INFO, logger="montrics_daemon.hardware_monitor.component_monitor"):
            component.start()
            provider.push(_FakeTelemetry(use=7))
            assert _wait_until(lambda: component.get_telemetry() == {"use": 7})

            assert _wait_until(lambda: component.get_telemetry() == {"use": 0}, timeout=1.0)

            provider.push(_FakeTelemetry(use=8))
            assert _wait_until(lambda: component.get_telemetry() == {"use": 8})

        warnings = [
            r
            for r in caplog.records
            if r.name == "montrics_daemon.hardware_monitor.component_monitor" and r.levelno >= logging.WARNING
        ]
        assert warnings == []
    finally:
        component.stop()


def test_listener_component_stop_closes_and_joins_thread():
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("listener-stop", provider)
    component.start()
    provider.push(_FakeTelemetry(use=3))
    assert _wait_until(lambda: component.get_telemetry() == {"use": 3})
    thread = component._thread
    assert thread is not None and thread.is_alive()

    try:
        component.stop()
        assert provider.closed == 1
        assert not thread.is_alive()
    finally:
        component.stop()


def test_listener_component_request_stop_does_not_join():
    gate = threading.Event()
    provider = _FakeListenerProvider(gate=gate)
    component = ComponentMonitor.listening("listener-request-stop", provider)
    component.start()
    thread = component._thread
    assert thread is not None
    try:
        assert _wait_until(lambda: provider.receive_calls >= 1)
        component.request_stop()
        assert provider.closed == 1
        assert thread.is_alive()
    finally:
        gate.set()
        component.stop()
    assert not thread.is_alive()


def test_listener_component_read_exception_logs_error_and_keeps_running(caplog):
    provider = _FakeListenerProvider()
    provider.fail_next(RuntimeError("boom"))
    component = ComponentMonitor.listening("listener-error", provider)
    try:
        with caplog.at_level(logging.ERROR, logger="montrics_daemon.hardware_monitor.component_monitor"):
            component.start()
            provider.push(_FakeTelemetry(use=11))
            assert _wait_until(lambda: component.get_telemetry() == {"use": 11})

        errors = [
            r
            for r in caplog.records
            if r.name == "montrics_daemon.hardware_monitor.component_monitor"
            and r.levelno == logging.ERROR
            and "Error reading telemetry" in r.getMessage()
        ]
        assert len(errors) == 1
        assert component._thread is not None and component._thread.is_alive()
    finally:
        component.stop()


def test_listener_component_exception_after_request_stop_ends_silently(caplog):
    gate = threading.Event()
    provider = _FakeListenerProvider(gate=gate)
    provider.fail_when_closed()
    component = ComponentMonitor.listening("listener-stop-error", provider)
    try:
        component.start()
        thread = component._thread
        assert thread is not None
        assert _wait_until(lambda: provider.receive_calls >= 1)

        with caplog.at_level(logging.INFO, logger="montrics_daemon.hardware_monitor.component_monitor"):
            component.request_stop()
            gate.set()
            component.join(timeout=2.0)

        assert provider.closed_raises >= 1
        assert not thread.is_alive()
        warnings = [
            r
            for r in caplog.records
            if r.name == "montrics_daemon.hardware_monitor.component_monitor" and r.levelno >= logging.WARNING
        ]
        assert warnings == []
    finally:
        gate.set()
        component.stop()


def test_listener_component_concurrent_reads_return_complete_snapshots():
    zero = {"use": 0}
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("listener-concurrent", provider)
    errors = []
    stop_readers = threading.Event()

    def reader() -> None:
        try:
            while not stop_readers.is_set():
                snap = component.get_telemetry()
                if set(snap.keys()) != set(zero.keys()):
                    errors.append(f"incomplete snapshot: {snap!r}")
                    return
        except Exception as exc:  # pragma: no cover - falha explícita
            errors.append(repr(exc))

    component.start()
    readers = [threading.Thread(target=reader) for _ in range(4)]
    try:
        for t in readers:
            t.start()
        for i in range(1, 201):
            provider.push(_FakeTelemetry(use=i))
            time.sleep(0.001)
        assert _wait_until(lambda: component.get_telemetry() == {"use": 200})
        stop_readers.set()
        for t in readers:
            t.join(timeout=2.0)
        assert errors == []
        assert all(not t.is_alive() for t in readers)
    finally:
        stop_readers.set()
        for t in readers:
            t.join(timeout=2.0)
        component.stop()


def test_component_monitor_restart_reopens_provider_and_clears_state():
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("listener-restart", provider)
    try:
        component.start()
        provider.push(_FakeTelemetry(use=21))
        assert _wait_until(lambda: component.get_telemetry() == {"use": 21})
        component.stop()
        assert provider.opened == 1
        assert provider.closed == 1
        component.start()
        provider.push(_FakeTelemetry(use=22))
        assert _wait_until(lambda: component.get_telemetry() == {"use": 22})
        component.stop()
        assert provider.opened == 2
        assert provider.closed == 2
    finally:
        component.stop()


def test_component_snapshot_reports_cold_start_as_unavailable():
    component = ComponentMonitor.polling(
        "snapshot-cold", _FakeProvider(5), poll_interval=0.02, stale_timeout=1.0
    )

    assert component.get_snapshot() == ({"use": 0}, False)
    assert component.get_telemetry() == {"use": 0}


def test_component_snapshot_reports_valid_sample_as_available():
    component = ComponentMonitor.polling(
        "snapshot-warm", _FakeProvider(42), poll_interval=0.02, stale_timeout=1.0
    )
    try:
        component.start()
        assert _wait_until(lambda: component.get_snapshot() == ({"use": 42}, True))
        assert component.get_telemetry() == {"use": 42}
    finally:
        component.stop()


def test_component_snapshot_expires_silently_to_zero_and_unavailable(caplog):
    provider = _FakeListenerProvider()
    component = ComponentMonitor.listening("snapshot-expiry", provider, idle_timeout=0.1)
    try:
        with caplog.at_level(logging.INFO, logger="montrics_daemon.hardware_monitor.component_monitor"):
            component.start()
            provider.push(_FakeTelemetry(use=9))
            assert _wait_until(lambda: component.get_snapshot() == ({"use": 9}, True))
            assert _wait_until(
                lambda: component.get_snapshot() == ({"use": 0}, False), timeout=1.0
            )
        warnings = [
            r
            for r in caplog.records
            if r.name == "montrics_daemon.hardware_monitor.component_monitor" and r.levelno >= logging.WARNING
        ]
        assert warnings == []
    finally:
        component.stop()


def test_hardware_monitor_snapshot_reports_availability_per_component():
    idle_provider = _FakeListenerProvider()
    active_provider = _FakeListenerProvider()
    components = {
        "idle": ComponentMonitor.listening("idle", idle_provider),
        "active": ComponentMonitor.listening("active", active_provider),
    }
    hw = HardwareMonitor(DaemonConfig(), components=components)
    try:
        hw.start()
        active_provider.push(_FakeTelemetry(use=17))
        assert _wait_until(
            lambda: hw.snapshot()[1] == {"idle": False, "active": True}
        )
        payload, available = hw.snapshot()
        assert available == {"idle": False, "active": True}
        assert payload == {"idle": {"use": 0}, "active": {"use": 17}}
        assert hw.get_telemetry() == payload
    finally:
        hw.stop()
