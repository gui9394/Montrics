import json
import logging
import os
import struct
import sys
import unittest
from unittest.mock import MagicMock, patch

import msgpack
import yaml

from montrics_daemon.config.models import DaemonConfig, DeviceConfig
from montrics_daemon.device.serial_device import (
    MAX_FIRMWARE_RX_BYTES,
    SerialDevice,
    decode_frame,
    encode_frame,
)
from montrics_daemon.hardware_monitor import HardwareMonitor


def test_serial_device_yaml_layout_loading():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file="device-layout/default_320x240/layout.yml"))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()
    assert layout["type"] == "layout_config"
    assert "screen" in layout
    assert layout["screen"]["bg_color"] == "#000000"
    assert "widgets" in layout
    assert len(layout["widgets"]) > 0

    # Ensure widgets have expected keys
    for widget in layout["widgets"]:
        assert "type" in widget
        assert "x" in widget
        assert "y" in widget


def test_empty_layout_file_resolves_to_default_layout():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file=""))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()

    assert layout["type"] == "layout_config"
    assert layout["screen"]["width"] == 320
    assert layout["screen"]["height"] == 240


def _pin_home(monkeypatch, home):
    """``expanduser`` lê HOME no Linux e USERPROFILE no Windows."""
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("MONTRICS_CONFIG", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    if sys.platform == "win32":
        monkeypatch.setenv("APPDATA", str(home / ".config"))


def test_layout_path_expands_tilde(tmp_path, monkeypatch):
    home_layout = tmp_path / "layouts" / "home-layout.yml"
    home_layout.parent.mkdir()
    home_layout.write_text(
        "screen:\n  width: 320\n  height: 240\n  bg_color: '#000000'\nwidgets: []\n",
        encoding="utf-8",
    )
    _pin_home(monkeypatch, tmp_path)

    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file="~/layouts/home-layout.yml"))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()

    assert layout["type"] == "layout_config"
    assert layout["screen"]["width"] == 320
    assert layout["widgets"] == []


def test_layout_relative_path_resolves_in_user_config(tmp_path, monkeypatch):
    config_layout = tmp_path / ".config" / "Montrics" / "custom-layout.yml"
    config_layout.parent.mkdir(parents=True)
    config_layout.write_text(
        "screen:\n  width: 320\n  height: 240\n  bg_color: '#111111'\nwidgets: []\n",
        encoding="utf-8",
    )
    _pin_home(monkeypatch, tmp_path)

    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file="custom-layout.yml"))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()

    assert layout["type"] == "layout_config"
    assert layout["screen"]["bg_color"] == "#111111"


def test_layout_missing_logs_clear_configuration_guidance(tmp_path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)

    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(
        device=DeviceConfig(layout_file="missing-layout/layout.yml")
    )
    dev = SerialDevice(mock_provider, config)

    with caplog.at_level(logging.ERROR):
        layout = dev.get_layout_payload()

    assert layout == {"type": "layout_config", "widgets": []}
    message = caplog.text
    assert "Consulted paths" in message
    assert "~/.config/Montrics/" in message
    assert "device.layout_file" in message
    assert "~/.config/Montrics/config.yml" in message


def test_legacy_layout_path_is_not_rewritten_or_migrated():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(
        device=DeviceConfig(layout_file="layouts/default_320x240/layout.yml")
    )
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()

    assert layout == {"type": "layout_config", "widgets": []}


def test_all_repository_layouts_fit_firmware_limit():
    mock_provider = MagicMock(spec=HardwareMonitor)
    for layout_file in (
        "device-layout/default_320x240/layout.yml",
        "device-layout/default_240x320/layout.yml",
        "device-layout/grid_320x240/layout.yml",
        "device-layout/grid_6_320x240/layout.yml",
    ):
        config = DaemonConfig(device=DeviceConfig(layout_file=layout_file))
        dev = SerialDevice(mock_provider, config)

        layout = dev.get_layout_payload()
        assert layout["type"] == "layout_config"
        frame = encode_frame(layout)
        payload_len = struct.unpack(">H", frame[2:4])[0]
        assert payload_len <= MAX_FIRMWARE_RX_BYTES, f"{layout_file} exceeded limit: {payload_len}"


def test_grid_landscape_layout_payload_fits_firmware_limit():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file="device-layout/grid_320x240/layout.yml"))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()
    assert layout["type"] == "layout_config"
    assert layout["screen"]["width"] == 320
    assert layout["screen"]["height"] == 240

    frame = encode_frame(layout)
    payload_len = struct.unpack(">H", frame[2:4])[0]
    assert payload_len <= MAX_FIRMWARE_RX_BYTES


def test_six_grid_landscape_layout_payload_fits_firmware_limit():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(layout_file="device-layout/grid_6_320x240/layout.yml"))
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()
    assert layout["type"] == "layout_config"
    assert layout["screen"]["width"] == 320
    assert layout["screen"]["height"] == 240

    frame = encode_frame(layout)
    payload_len = struct.unpack(">H", frame[2:4])[0]
    assert payload_len <= MAX_FIRMWARE_RX_BYTES


def test_encode_frame_msgpack_framing():
    test_dict = {"type": "data", "cpu_use": 75, "fps_out": 120}
    frame = encode_frame(test_dict)

    # Magic 0xAA 0x55
    assert frame[:2] == b"\xAA\x55"

    # 2 bytes big-endian length
    length = struct.unpack(">H", frame[2:4])[0]
    payload = frame[4:]
    assert len(payload) == length

    # Unpack MessagePack
    unpacked = msgpack.unpackb(payload, raw=False)
    assert unpacked == test_dict


def test_serial_device_telemetry_payload():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig()
    dev = SerialDevice(mock_provider, config)

    telemetry_map = {
        "cpu": {"use": 50, "clock": 4000, "temp": 60},
        "ram": {"use": 8192, "swap": 512},
        "gpu0": {"use": 90, "clock": 2200, "temp": 70, "vram_use": 4096, "vram_shared": 1024},
        "frame": {
            "fps_app": 60,
            "fps_app_min": 45,
            "ft_app": 16.66,
            "fps_out": 120,
            "fps_out_min": 90,
            "ft_out": 8.33,
            "fg_active": True,
        },
        "wan": {"down": 5120, "up": 1024},
    }

    payload = dev._format_telemetry_payload(
        telemetry_map, {"cpu": True, "ram": True, "gpu0": False, "frame": True, "wan": True}
    )
    assert payload["type"] == "data"
    assert payload["_status"] == {"cpu": True, "ram": True, "gpu0": False, "frame": True, "wan": True}
    assert payload["cpu"] == telemetry_map["cpu"]
    assert payload["ram"] == telemetry_map["ram"]
    assert payload["gpu0"] == telemetry_map["gpu0"]
    assert payload["frame"] == telemetry_map["frame"]
    assert payload["wan"] == telemetry_map["wan"]


class _FakeSnapshotProvider:
    def __init__(self, monitors, status):
        self._monitors = monitors
        self._status = status

    def snapshot(self):
        return self._monitors, self._status


class _FakeWriteSerial:
    def __init__(self):
        self.is_open = True
        self.written = []

    def write(self, frame):
        self.written.append(bytes(frame))


def test_run_loop_sends_data_packet_with_monitor_status():
    monitors = {"cpu": {"use": 42, "temp": 55}, "gpu": {"use": 0}}
    provider = _FakeSnapshotProvider(monitors, {"cpu": True, "gpu": False})
    config = DaemonConfig()
    dev = SerialDevice(provider, config)
    fake_port = _FakeWriteSerial()
    dev.serial_port = fake_port
    dev.running = True

    def _stop(_seconds):
        dev.running = False

    with patch("montrics_daemon.device.serial_device.time.sleep", side_effect=_stop):
        dev._run_loop()

    assert len(fake_port.written) == 1
    decoded = decode_frame(_FakeByteSerial(fake_port.written[0]), timeout=0.5)
    assert decoded["type"] == "data"
    assert decoded["_status"] == {"cpu": True, "gpu": False}
    assert decoded["cpu"] == monitors["cpu"]
    assert decoded["gpu"] == monitors["gpu"]


def test_run_loop_skips_frame_when_no_monitors_configured():
    provider = _FakeSnapshotProvider({}, {})
    config = DaemonConfig()
    dev = SerialDevice(provider, config)
    fake_port = _FakeWriteSerial()
    dev.serial_port = fake_port
    dev.running = True

    def _stop(_seconds):
        dev.running = False

    with patch("montrics_daemon.device.serial_device.time.sleep", side_effect=_stop):
        dev._run_loop()

    assert fake_port.written == []


class _FakeByteSerial:
    def __init__(self, stream: bytes):
        self._buf = bytearray(stream)

    def read(self, n: int) -> bytes:
        if not self._buf:
            return b""
        chunk = bytes(self._buf[:n])
        del self._buf[:n]
        return chunk


def test_decode_frame_ignores_corrupt_msgpack_and_reads_valid_frame():
    corrupt_payload = b"\xc1\xc1\xff"  # 0xc1 is never-used msgpack byte
    corrupt_frame = b"\xAA\x55" + struct.pack(">H", len(corrupt_payload)) + corrupt_payload
    valid_frame = encode_frame({"type": "device_info", "device": "Montrics"})

    fake_ser = _FakeByteSerial(b"\x00\xAA\x11" + corrupt_frame + valid_frame)
    decoded = decode_frame(fake_ser, timeout=0.5)
    assert decoded == {"type": "device_info", "device": "Montrics"}


def test_decode_frame_ignores_oversized_length_and_reads_valid_frame():
    oversized_header = b"\xAA\x55" + struct.pack(">H", MAX_FIRMWARE_RX_BYTES + 10)
    valid_frame = encode_frame({"type": "device_info", "device": "Montrics"})

    fake_ser = _FakeByteSerial(oversized_header + valid_frame)
    decoded = decode_frame(fake_ser, timeout=0.5)
    assert decoded == {"type": "device_info", "device": "Montrics"}


def test_connect_to_device_requires_fixed_port():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(serial_port=""))
    dev = SerialDevice(mock_provider, config)

    with patch("montrics_daemon.device.serial_device.serial.Serial") as mock_serial:
        assert dev._connect_to_device() is False
        mock_serial.assert_not_called()


def test_connect_to_device_sets_read_and_write_timeouts():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(serial_port="/dev/ttyUSB0"))
    dev = SerialDevice(mock_provider, config)

    fake_ser = MagicMock()
    with patch("montrics_daemon.device.serial_device.serial.Serial", return_value=fake_ser), patch(
        "montrics_daemon.device.serial_device.time.sleep"
    ):
        ok = dev._connect_to_device()

    assert ok is True
    assert fake_ser.timeout == 1
    assert fake_ser.write_timeout == 1


def test_initialize_session_aborts_without_valid_handshake():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(serial_port="/dev/ttyUSB0", baud_rate=460800))
    dev = SerialDevice(mock_provider, config)

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    with patch("montrics_daemon.device.serial_device.time.sleep"), patch(
        "montrics_daemon.device.serial_device.decode_frame", return_value={}
    ):
        ok = dev._initialize_session()

    assert ok is False
    assert dev.serial_port is None
    fake_port.close.assert_called_once()
    # Apenas os 2 device_search (460800 e fallback 115200), sem config nem layout_config
    assert fake_port.write.call_count == 2
    for call in fake_port.write.call_args_list:
        raw_frame = call.args[0]
        unpacked = msgpack.unpackb(raw_frame[4:], raw=False)
        assert unpacked["type"] == "device_search"


def test_initialize_session_fallback_115200_and_sends_layout():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(serial_port="/dev/ttyUSB0", baud_rate=460800))
    dev = SerialDevice(mock_provider, config)
    dev.get_layout_payload = MagicMock(return_value={"type": "layout_config", "widgets": []})

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    dev_info = {"type": "device_info", "device": "Montrics", "screen": {"rotation": "landscape"}}
    layout_ack = {"type": "layout_ack", "status": "ok"}

    with patch("montrics_daemon.device.serial_device.time.sleep"), patch(
        "montrics_daemon.device.serial_device.decode_frame", side_effect=[{}, dev_info, layout_ack]
    ):
        ok = dev._initialize_session()

    assert ok is True
    assert fake_port.baudrate == 115200
    fake_port.reset_input_buffer.assert_called_once()
    written_types = [msgpack.unpackb(c.args[0][4:], raw=False)["type"] for c in fake_port.write.call_args_list]
    assert written_types == ["device_search", "device_search", "layout_config"]


def test_send_layout_config_blocks_oversized_payload():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device=DeviceConfig(serial_port="/dev/ttyUSB0"))
    dev = SerialDevice(mock_provider, config)
    dev.get_layout_payload = MagicMock(
        return_value={"type": "layout_config", "blob": b"x" * (MAX_FIRMWARE_RX_BYTES + 100)}
    )

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    with patch("montrics_daemon.device.serial_device.time.sleep"), patch(
        "montrics_daemon.device.serial_device.decode_frame",
        return_value={"type": "device_info", "device": "Montrics"},
    ):
        ok = dev._initialize_session()

    assert ok is False
    assert dev.serial_port is None
    fake_port.close.assert_called_once()
    written_types = [msgpack.unpackb(c.args[0][4:], raw=False)["type"] for c in fake_port.write.call_args_list]
    assert written_types == ["device_search"]
