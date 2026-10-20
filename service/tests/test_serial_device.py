import json
import os
import struct
import unittest
from unittest.mock import MagicMock

import msgpack
import yaml

from config.models import DaemonConfig
from device.serial_device import SerialDevice, encode_frame
from hardware_monitor import CpuTelemetry, FrameTelemetry, GpuTelemetry, HardwareMonitor


def test_serial_device_yaml_layout_loading():
    mock_provider = MagicMock(spec=HardwareMonitor)
    config = DaemonConfig()
    config.layout_file = "layouts/default_320x240/layout.yml"
    dev = SerialDevice(mock_provider, config)

    layout = dev.get_layout_payload()
    assert layout["type"] == "layout_config"
    assert "screen" in layout
    assert layout["screen"]["width"] == 320
    assert layout["screen"]["height"] == 240
    assert "widgets" in layout
    assert len(layout["widgets"]) > 0

    # Ensure widgets have expected keys
    for widget in layout["widgets"]:
        assert "type" in widget
        assert "x" in widget
        assert "y" in widget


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

    cpu = CpuTelemetry(cpu_use=50, cpu_temp=60, cpu_clock=4000, ram_bytes=8 * 1024**3)
    gpu = GpuTelemetry(gpu_use=90, gpu_temp=70, gpu_clock=2200, vram_bytes=4 * 1024**3)
    frame = FrameTelemetry(
        fps_app=60, fps_app_min=45, ft_app=16.66,
        fps_out=120, fps_out_min=90, ft_out=8.33,
        fg_active=True
    )

    payload = dev._format_telemetry_payload((cpu, gpu, frame))
    assert payload["type"] == "data"
    assert payload["cpu_use"] == 50
    assert payload["cpu_clock"] == 4000
    assert payload["cpu_temp"] == 60
    assert payload["ram_use"] == 8.0
    assert payload["gpu_use"] == 90
    assert payload["gpu_clock"] == 2200
    assert payload["gpu_temp"] == 70
    assert payload["vram_use"] == 4.0
    assert payload["fps_app"] == 60
    assert payload["fps_app_min"] == 45
    assert payload["fps_out"] == 120
    assert payload["fps_out_min"] == 90
    assert payload["ft_app"] == 16.66
    assert payload["ft_out"] == 8.33
    assert payload["fg_active"] is True
