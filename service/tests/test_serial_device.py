import json
import os
import struct
import unittest
from unittest.mock import MagicMock, patch

import msgpack
import yaml

from config.models import DaemonConfig
from device.serial_device import (
    MAX_FIRMWARE_RX_BYTES,
    SerialDevice,
    decode_frame,
    encode_frame,
)
from hardware_monitor import CpuTelemetry, FrameTelemetry, GpuTelemetry, HardwareMonitor, NetworkTelemetry


def test_serial_device_yaml_layout_loading():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig()
    config.layout_file = "layouts/default_320x240/layout.yml"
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


def test_grid_landscape_layout_payload_fits_firmware_limit():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig()
    config.layout_file = "layouts/grid_320x240/layout.yml"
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
    config = DaemonConfig()
    config.layout_file = "layouts/grid_6_320x240/layout.yml"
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

    cpu = CpuTelemetry(
        cpu_use=50,
        cpu_temp=60,
        cpu_clock=4000,
        ram_bytes=8 * 1024**3,
        ram_swap_bytes=512 * 1024**2,
    )
    gpu = GpuTelemetry(
        gpu_use=90,
        gpu_temp=70,
        gpu_clock=2200,
        vram_bytes=4 * 1024**3,
        vram_shared_bytes=1024**3,
    )
    frame = FrameTelemetry(
        fps_app=60, fps_app_min=45, ft_app=16.66,
        fps_out=120, fps_out_min=90, ft_out=8.33,
        fg_active=True
    )
    net = NetworkTelemetry(rx_bytes_per_sec=5 * 1024 * 1024, tx_bytes_per_sec=1024 * 1024)

    payload = dev._format_telemetry_payload((cpu, gpu, frame, net))
    assert payload["type"] == "data"
    assert payload["cpu_use"] == 50
    assert payload["cpu_clock"] == 4000
    assert payload["cpu_temp"] == 60
    assert payload["ram_use"] == 8192
    assert payload["ram_swap"] == 512
    assert payload["gpu_use"] == 90
    assert payload["gpu_clock"] == 2200
    assert payload["gpu_temp"] == 70
    assert payload["vram_use"] == 4096
    assert payload["vram_shared"] == 1024
    assert payload["fps_app"] == 60
    assert payload["fps_app_min"] == 45
    assert payload["fps_out"] == 120
    assert payload["fps_out_min"] == 90
    assert payload["ft_app"] == 16.66
    assert payload["ft_out"] == 8.33
    assert payload["fg_active"] is True
    assert payload["net_down"] == 5120
    assert payload["net_up"] == 1024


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
    config = DaemonConfig(device_serial_port="")
    dev = SerialDevice(mock_provider, config)

    with patch("device.serial_device.serial.Serial") as mock_serial:
        assert dev._connect_to_device() is False
        mock_serial.assert_not_called()


def test_initialize_session_aborts_without_valid_handshake():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device_serial_port="/dev/ttyUSB0", device_baud_rate=460800)
    dev = SerialDevice(mock_provider, config)

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    with patch("device.serial_device.time.sleep"), patch(
        "device.serial_device.decode_frame", return_value={}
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
    config = DaemonConfig(device_serial_port="/dev/ttyUSB0", device_baud_rate=460800)
    dev = SerialDevice(mock_provider, config)
    dev.get_layout_payload = MagicMock(return_value={"type": "layout_config", "widgets": []})

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    dev_info = {"type": "device_info", "device": "Montrics", "screen": {"rotation": "landscape"}}
    layout_ack = {"type": "layout_ack", "status": "ok"}

    with patch("device.serial_device.time.sleep"), patch(
        "device.serial_device.decode_frame", side_effect=[{}, dev_info, layout_ack]
    ):
        ok = dev._initialize_session()

    assert ok is True
    assert fake_port.baudrate == 115200
    fake_port.reset_input_buffer.assert_called_once()
    written_types = [msgpack.unpackb(c.args[0][4:], raw=False)["type"] for c in fake_port.write.call_args_list]
    assert written_types == ["device_search", "device_search", "layout_config"]


def test_send_layout_config_blocks_oversized_payload():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig(device_serial_port="/dev/ttyUSB0")
    dev = SerialDevice(mock_provider, config)
    dev.get_layout_payload = MagicMock(
        return_value={"type": "layout_config", "blob": b"x" * (MAX_FIRMWARE_RX_BYTES + 100)}
    )

    fake_port = MagicMock()
    fake_port.port = "/dev/ttyUSB0"
    fake_port.baudrate = 460800
    dev.serial_port = fake_port

    with patch("device.serial_device.time.sleep"), patch(
        "device.serial_device.decode_frame",
        return_value={"type": "device_info", "device": "Montrics"},
    ):
        ok = dev._initialize_session()

    assert ok is False
    assert dev.serial_port is None
    fake_port.close.assert_called_once()
    written_types = [msgpack.unpackb(c.args[0][4:], raw=False)["type"] for c in fake_port.write.call_args_list]
    assert written_types == ["device_search"]
