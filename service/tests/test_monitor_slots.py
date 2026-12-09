import logging
import threading
import time
from typing import Any, Dict

from config.models import DaemonConfig, HardwareConfig
from hardware_monitor.base import TelemetryProvider
from hardware_monitor.hardware_monitor import HardwareMonitor, MonitorRegistry
from hardware_monitor.slots import PollingSlot


class _FakeProvider(TelemetryProvider):
    def __init__(self, value: Dict[str, Any], zero: Dict[str, Any]):
        self.value = dict(value)
        self.zero = dict(zero)
        self.calls = 0

    def collect(self) -> Dict[str, Any]:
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

    def collect(self) -> Dict[str, Any]:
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
        "healthy": PollingSlot("healthy", healthy_provider, poll_interval=0.02, stale_timeout=0.12),
        "blocked": PollingSlot("blocked", blocked_provider, poll_interval=0.02, stale_timeout=0.12),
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
            "fake": lambda mid, cfg, hw: PollingSlot(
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
