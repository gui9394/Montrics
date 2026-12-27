"""Console do display, com escuta de quadros e sem a porta serial."""

from pathlib import Path

import pytest

from montrics_daemon.config.models import DaemonConfig, DeviceConfig, HardwareConfig
from montrics_daemon.hardware_monitor.base import TelemetryProvider
from montrics_daemon.hardware_monitor.cpu.core import CpuTelemetry
from montrics_daemon.hardware_monitor.frame.core import FrameTelemetry
from montrics_daemon.hardware_monitor.frame.frame_udp import FrameUdpProvider
from montrics_daemon.hardware_monitor.names import clean_hardware_name
from montrics_daemon.preview import (
    PreviewSampler,
    _fps_note,
    build_preview_provider,
    format_console,
    main,
    sample_payload,
    start_frame_bridge,
)


class _ScriptedProvider(TelemetryProvider):
    def __init__(self, samples):
        super().__init__(CpuTelemetry)
        self.samples = list(samples)
        self.opened = 0
        self.closed = 0

    def open(self):
        self.opened += 1

    def close(self):
        self.closed += 1

    def read(self):
        if not self.samples:
            return None
        return self.samples.pop(0)


def _config():
    return DaemonConfig(
        device=DeviceConfig(layout_file="device-layout/default_320x240/layout.yml", poll_interval=1000),
        hardware=HardwareConfig(poll_interval=500, stale_timeout=2000),
        monitors={
            "cpu": {"type": "cpu", "socket_id": 0},
            "frame": {"type": "frame_udp", "port": 9881},
        },
    )


def test_frame_preview_uses_udp_provider_without_binding_yet():
    provider = build_preview_provider("frame", {"type": "frame_udp", "port": 9881})
    assert isinstance(provider, FrameUdpProvider)
    assert provider.sock is None
    assert provider.schema()["fps_out"] == 0


def test_sample_payload_publishes_second_read_and_zero_frame():
    cpu = _ScriptedProvider([CpuTelemetry(use=1, clock=1000, temp=0), CpuTelemetry(use=27, clock=2900, temp=0)])

    def factory(monitor_id, cfg):
        if cfg["type"] == "cpu":
            return cpu
        return build_preview_provider(monitor_id, cfg)

    payload = sample_payload(_config(), pause=0, provider_factory=factory)

    assert payload["type"] == "data"
    assert payload["cpu"] == {"use": 27, "clock": 2900, "temp": 0, "name": ""}
    assert payload["_status"]["cpu"] is True
    assert payload["frame"]["fps_out"] == 0
    assert payload["_status"]["frame"] is False
    assert cpu.closed == 1


def test_sampler_marks_failed_read_unavailable():
    class Broken(TelemetryProvider):
        def __init__(self):
            super().__init__(CpuTelemetry)

        def read(self):
            raise RuntimeError("sensor")

    sampler = PreviewSampler(
        _config(),
        provider_factory=lambda monitor_id, cfg: Broken() if cfg["type"] == "cpu" else build_preview_provider(monitor_id, cfg),
    )
    try:
        payload = sampler.read()
    finally:
        sampler.close()

    assert payload["_status"]["cpu"] is False
    assert payload["cpu"] == {"use": 0, "clock": 0, "temp": 0, "name": ""}


def test_console_keeps_the_last_fps_between_polls():
    class _Frames(TelemetryProvider):
        def __init__(self):
            super().__init__(FrameTelemetry)
            self._left = [
                FrameTelemetry(fps_out=144, fps_out_min=90, fps_app=144, fps_app_min=90),
                None,
            ]

        def read(self):
            if not self._left:
                return None
            return self._left.pop(0)

    config = DaemonConfig(
        monitors={"frame": {"type": "frame_udp", "port": 9881}},
    )
    sampler = PreviewSampler(config, provider_factory=lambda _monitor_id, _cfg: _Frames(), stale_s=5)
    try:
        first = sampler.read()
        second = sampler.read()
    finally:
        sampler.close()

    assert first["frame"]["fps_out"] == 144
    assert second["frame"]["fps_out"] == 144
    assert second["_status"]["frame"] is True


def test_hardware_name_drops_trademark_and_clock():
    raw = "Intel(R) Core(TM) i5-10400F CPU @ 2.90GHz"
    assert clean_hardware_name(raw) == "Intel Core i5-10400F"
    assert len(clean_hardware_name("N" * 40)) == 20


def test_console_prints_the_machine_names(capsys):
    text = format_console(
        {
            "cpu": {"name": "Intel Core i5-10400F", "use": 26, "clock": 2904, "temp": 0},
            "ram": {"use": 11571},
            "gpu": {
                "name": "NVIDIA GeForce RTX 3060",
                "use": 2,
                "clock": 210,
                "temp": 44,
                "vram_use": 2700,
                "vram_shared": 90,
            },
            "frame": {"fps_out": 0, "fps_out_min": 0},
        }
    )
    assert "Intel Core i5-10400F" in text
    assert "NVIDIA GeForce RTX 3060" in text
    assert "11600" not in text
    assert "6600" not in text


def test_default_layout_binds_equipment_names():
    layout = Path(__file__).resolve().parents[2] / "device-layout" / "default_320x240" / "layout.yml"
    text = layout.read_text(encoding="utf-8")
    assert "value: cpu.name" in text
    assert "value: gpu.name" in text
    assert "Intel i5 11600K" not in text
    assert "AMD RX 6600XT" not in text


def test_main_once_writes_the_console(monkeypatch, capsys):
    payload = {
        "cpu": {"name": "Intel Core i5-10400F", "use": 26, "clock": 2904, "temp": 0},
        "ram": {"use": 11571},
        "gpu": {"name": "NVIDIA GeForce RTX 3060", "use": 2, "clock": 210, "temp": 44, "vram_use": 0, "vram_shared": 0},
        "frame": {"fps_out": 0, "fps_out_min": 0},
    }

    class _Sampler:
        def __init__(self, _config, provider_factory=None, stale_s=2.0):
            pass

        def read(self):
            return payload

        def close(self):
            pass

    monkeypatch.setattr("montrics_daemon.preview.PreviewSampler", _Sampler)
    monkeypatch.setattr("montrics_daemon.preview.start_frame_bridge", lambda _config: None)
    monkeypatch.setattr("montrics_daemon.preview.ConfigManager.load", lambda self: _config())
    monkeypatch.setattr("montrics_daemon.preview._pause_seconds", lambda _config: 0)

    assert main(["--once"]) == 0
    out = capsys.readouterr().out
    assert "Intel Core i5-10400F" in out
    assert "NVIDIA GeForce RTX 3060" in out


class _StoppedBridge:
    def poll(self):
        return 1


@pytest.fixture
def windows_console(monkeypatch):
    monkeypatch.setattr("montrics_daemon.preview.uses_presentmon", lambda: True)


def test_linux_console_listens_without_presentmon(monkeypatch):
    monkeypatch.setattr("montrics_daemon.preview.uses_presentmon", lambda: False)
    assert start_frame_bridge(_config()) is None
    assert _fps_note(None) == ""


def test_fps_note_names_the_missing_executable(windows_console):
    assert _fps_note(None) == "PresentMon ausente"


def test_fps_note_says_when_windows_denies_the_trace(windows_console, monkeypatch):
    monkeypatch.setattr("montrics_daemon.preview._presentmon_capturing", lambda: False)
    monkeypatch.setattr("montrics_daemon.preview._presentmon_denied", lambda: True)
    assert _fps_note(_StoppedBridge()) == "PresentMon precisa de administrador"


def test_fps_note_stays_quiet_when_another_presentmon_is_capturing(windows_console, monkeypatch):
    monkeypatch.setattr("montrics_daemon.preview._presentmon_capturing", lambda: True)
    monkeypatch.setattr("montrics_daemon.preview._presentmon_denied", lambda: True)
    assert _fps_note(_StoppedBridge()) == ""


def test_presentmon_denied_reads_the_access_denied_log(monkeypatch, tmp_path):
    log = tmp_path / "montrics-presentmon.log"
    log.write_text("error: failed to start trace session: access denied.\n", encoding="utf-8")
    monkeypatch.setattr("montrics_daemon.preview.presentmon_log_path", lambda: str(log))
    from montrics_daemon.preview import _presentmon_denied

    assert _presentmon_denied() is True


def test_presentmon_denied_reads_the_utf16_log_presentmon_writes(monkeypatch, tmp_path):
    log = tmp_path / "montrics-presentmon.log"
    log.write_bytes("error: failed to start trace session: access denied.\n".encode("utf-16"))
    monkeypatch.setattr("montrics_daemon.preview.presentmon_log_path", lambda: str(log))
    from montrics_daemon.preview import _presentmon_denied

    assert _presentmon_denied() is True
