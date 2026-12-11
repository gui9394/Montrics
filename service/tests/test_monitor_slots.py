import logging
import queue
import threading
import time
from typing import Any, Dict, Optional

from config.models import DaemonConfig, HardwareConfig
from hardware_monitor.base import TelemetryProvider
from hardware_monitor.hardware_monitor import HardwareMonitor, MonitorRegistry
from hardware_monitor.slots import ComponentMonitor


class _FakeProvider(TelemetryProvider):
    def __init__(self, value: Dict[str, Any], zero: Dict[str, Any]):
        self.value = dict(value)
        self.zero = dict(zero)
        self.calls = 0

    def acquire(self) -> Optional[Dict[str, Any]]:
        self.calls += 1
        return dict(self.value)

    def zero_payload(self) -> Dict[str, Any]:
        return dict(self.zero)


class _BlockingProvider(TelemetryProvider):
    def __init__(self, unblock_event: threading.Event):
        self.unblock_event = unblock_event
        self.active_calls = 0
        self.max_concurrent_calls = 0
        self._guard = threading.Lock()

    def acquire(self) -> Optional[Dict[str, Any]]:
        with self._guard:
            self.active_calls += 1
            self.max_concurrent_calls = max(self.max_concurrent_calls, self.active_calls)
        try:
            self.unblock_event.wait(timeout=2.0)
            return {"use": 77}
        finally:
            with self._guard:
                self.active_calls -= 1

    def zero_payload(self) -> Dict[str, Any]:
        return {"use": 0}


def test_polling_slot_stale_timeout_zeroes_only_blocked_monitor_and_recovers(caplog):
    unblock = threading.Event()
    blocked_provider = _BlockingProvider(unblock)
    healthy_provider = _FakeProvider({"use": 42}, {"use": 0})

    cfg = DaemonConfig(
        hardware=HardwareConfig(poll_interval=20, stale_timeout=120),
        monitors={"healthy": {"type": "cpu"}, "blocked": {"type": "amd_gpu"}},
    )
    slots = {
        "healthy": ComponentMonitor.polling("healthy", healthy_provider, poll_interval=0.02, stale_timeout=0.12),
        "blocked": ComponentMonitor.polling("blocked", blocked_provider, poll_interval=0.02, stale_timeout=0.12),
    }

    hw = HardwareMonitor(cfg, slots=slots)
    with caplog.at_level(logging.INFO, logger="hardware_monitor.slots"):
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


def test_monitor_registry_builds_multiple_instances_with_distinct_ids():
    registry = MonitorRegistry(
        builders={
            "fake": lambda mid, cfg, hw: ComponentMonitor.polling(
                mid,
                _FakeProvider({"id_val": cfg.get("v", 1)}, {"id_val": 0}),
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
        assert snap == {"gpu0": {"id_val": 10}, "gpu1": {"id_val": 20}}
    finally:
        hw.stop()


class _FakeListenerProvider(TelemetryProvider):
    """Provedor de eventos controlável para exercitar `ComponentMonitor`."""

    def __init__(
        self,
        zero: Optional[Dict[str, Any]] = None,
        gate: Optional[threading.Event] = None,
    ):
        self._zero = dict(zero or {"use": 0})
        self._queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()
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

    def push(self, sample: Dict[str, Any]) -> None:
        self._queue.put(dict(sample))

    def fail_next(self, exc: BaseException) -> None:
        with self._lock:
            self._raise_next = exc

    def fail_when_closed(self) -> None:
        with self._lock:
            self._raise_when_closed = True

    def acquire(self) -> Optional[Dict[str, Any]]:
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

    def zero_payload(self) -> Dict[str, Any]:
        return dict(self._zero)


def _wait_until(pred, timeout: float = 1.0, interval: float = 0.01) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(interval)
    return pred()


def test_listener_slot_start_opens_provider_and_publishes_samples():
    provider = _FakeListenerProvider()
    slot = ComponentMonitor.listening("listener-start", provider)
    try:
        slot.start()
        assert provider.opened == 1

        thread = slot._thread
        assert thread is not None
        assert thread.name == "ComponentMonitor[listener-start]"
        assert thread.daemon is True

        assert slot.get_telemetry() == {"use": 0}
        provider.push({"use": 41})
        assert _wait_until(lambda: slot.get_telemetry() == {"use": 41})

        provider.push({"use": 42})
        assert _wait_until(lambda: slot.get_telemetry() == {"use": 42})
    finally:
        slot.stop()


def test_listener_slot_idle_timeout_zeroes_without_warning_and_recovers(caplog):
    provider = _FakeListenerProvider()
    slot = ComponentMonitor.listening("listener-idle", provider, idle_timeout=0.15)
    try:
        with caplog.at_level(logging.INFO, logger="hardware_monitor.slots"):
            slot.start()
            provider.push({"use": 7})
            assert _wait_until(lambda: slot.get_telemetry() == {"use": 7})

            assert _wait_until(lambda: slot.get_telemetry() == {"use": 0}, timeout=1.0)

            provider.push({"use": 8})
            assert _wait_until(lambda: slot.get_telemetry() == {"use": 8})

        warnings = [
            r
            for r in caplog.records
            if r.name == "hardware_monitor.slots" and r.levelno >= logging.WARNING
        ]
        assert warnings == []
    finally:
        slot.stop()


def test_listener_slot_stop_closes_and_joins_thread():
    provider = _FakeListenerProvider()
    slot = ComponentMonitor.listening("listener-stop", provider)
    slot.start()
    provider.push({"use": 3})
    assert _wait_until(lambda: slot.get_telemetry() == {"use": 3})
    thread = slot._thread
    assert thread is not None and thread.is_alive()

    try:
        slot.stop()
        assert provider.closed == 1
        assert not thread.is_alive()
    finally:
        slot.stop()


def test_listener_slot_request_stop_does_not_join():
    gate = threading.Event()
    provider = _FakeListenerProvider(gate=gate)
    slot = ComponentMonitor.listening("listener-request-stop", provider)
    slot.start()
    thread = slot._thread
    assert thread is not None
    try:
        assert _wait_until(lambda: provider.receive_calls >= 1)
        slot.request_stop()
        assert provider.closed == 1
        assert thread.is_alive()
    finally:
        gate.set()
        slot.stop()
    assert not thread.is_alive()


def test_listener_slot_acquire_exception_logs_error_and_keeps_running(caplog):
    provider = _FakeListenerProvider()
    provider.fail_next(RuntimeError("boom"))
    slot = ComponentMonitor.listening("listener-error", provider)
    try:
        with caplog.at_level(logging.ERROR, logger="hardware_monitor.slots"):
            slot.start()
            provider.push({"use": 11})
            assert _wait_until(lambda: slot.get_telemetry() == {"use": 11})

        errors = [
            r
            for r in caplog.records
            if r.name == "hardware_monitor.slots"
            and r.levelno == logging.ERROR
            and "Error acquiring telemetry" in r.getMessage()
        ]
        assert len(errors) == 1
        assert slot._thread is not None and slot._thread.is_alive()
    finally:
        slot.stop()


def test_listener_slot_exception_after_request_stop_ends_silently(caplog):
    gate = threading.Event()
    provider = _FakeListenerProvider(gate=gate)
    provider.fail_when_closed()
    slot = ComponentMonitor.listening("listener-stop-error", provider)
    try:
        slot.start()
        thread = slot._thread
        assert thread is not None
        assert _wait_until(lambda: provider.receive_calls >= 1)

        with caplog.at_level(logging.INFO, logger="hardware_monitor.slots"):
            slot.request_stop()
            gate.set()
            slot.join(timeout=2.0)

        assert provider.closed_raises >= 1
        assert not thread.is_alive()
        warnings = [
            r
            for r in caplog.records
            if r.name == "hardware_monitor.slots" and r.levelno >= logging.WARNING
        ]
        assert warnings == []
    finally:
        gate.set()
        slot.stop()


def test_listener_slot_concurrent_reads_return_complete_snapshots():
    zero = {"use": 0, "fps": 0.0}
    provider = _FakeListenerProvider(zero=zero)
    slot = ComponentMonitor.listening("listener-concurrent", provider)
    errors = []
    stop_readers = threading.Event()

    def reader() -> None:
        try:
            while not stop_readers.is_set():
                snap = slot.get_telemetry()
                if set(snap.keys()) != set(zero.keys()):
                    errors.append(f"incomplete snapshot: {snap!r}")
                    return
        except Exception as exc:  # pragma: no cover - falha explícita
            errors.append(repr(exc))

    slot.start()
    readers = [threading.Thread(target=reader) for _ in range(4)]
    try:
        for t in readers:
            t.start()
        for i in range(1, 201):
            provider.push({"use": i, "fps": float(i)})
            time.sleep(0.001)
        assert _wait_until(lambda: slot.get_telemetry() == {"use": 200, "fps": 200.0})
        stop_readers.set()
        for t in readers:
            t.join(timeout=2.0)
        assert errors == []
        assert all(not t.is_alive() for t in readers)
    finally:
        stop_readers.set()
        for t in readers:
            t.join(timeout=2.0)
        slot.stop()


def test_component_monitor_restart_reopens_provider_and_clears_state():
    provider = _FakeListenerProvider()
    slot = ComponentMonitor.listening("listener-restart", provider)
    try:
        slot.start()
        provider.push({"use": 21})
        assert _wait_until(lambda: slot.get_telemetry() == {"use": 21})
        slot.stop()
        assert provider.opened == 1
        assert provider.closed == 1
        slot.start()
        provider.push({"use": 22})
        assert _wait_until(lambda: slot.get_telemetry() == {"use": 22})
        slot.stop()
        assert provider.opened == 2
        assert provider.closed == 2
    finally:
        slot.stop()
