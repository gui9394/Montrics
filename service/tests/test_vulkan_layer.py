import json
import logging
import os
import socket
import sys
import threading
import time
import unittest
from dataclasses import asdict
from unittest import mock

# Ensure service path is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.models import DaemonConfig
from hardware_monitor.frame.core import FrameTelemetry
from hardware_monitor.frame.vulkan_layer import VulkanFrameProvider
from hardware_monitor.hardware_monitor import HardwareMonitor
from hardware_monitor.component_monitor import ComponentMonitor

TELEMETRY_KEYS = {
    "fps_app",
    "fps_app_min",
    "ft_app",
    "fps_out",
    "fps_out_min",
    "ft_out",
    "fg_active",
}


class TestVulkanFrameProviderParsing(unittest.TestCase):
    """Parsing puro de pacotes, sem socket ou thread."""

    def test_comma_decimal_fallback(self):
        # Payload gerado sob locale pt_BR ("char 42" error)
        raw = (
            '{"fps_app":3,"fps_app_min":1,"ft_app":603,68,'
            '"fps_out":3,"fps_out_min":1,"ft_out":603,68,"fg_active":false}'
        )
        telemetry = VulkanFrameProvider.parse_packet(raw)
        self.assertEqual(telemetry.fps_app, 3)
        self.assertAlmostEqual(telemetry.ft_app, 603.68, places=2)
        self.assertEqual(telemetry.fps_out, 3)
        self.assertAlmostEqual(telemetry.ft_out, 603.68, places=2)
        self.assertFalse(telemetry.fg_active)

    def test_frame_times_rounded_to_two_places(self):
        telemetry = VulkanFrameProvider.parse_packet(
            json.dumps({
                "fps_app": 60,
                "ft_app": 16.6667,
                "fps_out": 120,
                "ft_out": 8.3333,
                "fg_active": True,
            })
        )
        self.assertEqual(telemetry.ft_app, 16.67)
        self.assertEqual(telemetry.ft_out, 8.33)
        self.assertIs(telemetry.fg_active, True)

    def test_normal_rendering(self):
        # 60 FPS in and 60 FPS out, fg_active=false
        payload = {
            "fps_app": 60,
            "fps_app_min": 55,
            "ft_app": 16.66,
            "fps_out": 60,
            "fps_out_min": 55,
            "ft_out": 16.66,
            "fg_active": False,
        }
        telemetry = VulkanFrameProvider.parse_packet(json.dumps(payload))
        self.assertEqual(telemetry.fps_app, 60)
        self.assertEqual(telemetry.fps_out, 60)
        self.assertFalse(telemetry.fg_active)

    def test_sudden_framerate_transition_no_fg(self):
        # Sudden FPS drop: 140 -> 40 without Frame Generation
        drop = {
            "fps_app": 40,
            "fps_app_min": 35,
            "ft_app": 25.00,
            "fps_out": 40,
            "fps_out_min": 35,
            "ft_out": 25.00,
            "fg_active": False,
        }
        telemetry = VulkanFrameProvider.parse_packet(json.dumps(drop))
        self.assertEqual(telemetry.fps_app, 40)
        self.assertEqual(telemetry.fps_out, 40)
        self.assertFalse(telemetry.fg_active)

        # Sudden FPS jump: 40 -> 140
        jump = {
            "fps_app": 140,
            "fps_app_min": 120,
            "ft_app": 7.14,
            "fps_out": 140,
            "fps_out_min": 120,
            "ft_out": 7.14,
            "fg_active": False,
        }
        telemetry = VulkanFrameProvider.parse_packet(json.dumps(jump))
        self.assertEqual(telemetry.fps_app, 140)
        self.assertEqual(telemetry.fps_out, 140)
        self.assertFalse(telemetry.fg_active)

    def test_frame_generation_active(self):
        # Frame Generation active: 60 FPS Native App, 120 FPS Output
        payload = {
            "fps_app": 60,
            "fps_app_min": 52,
            "ft_app": 16.66,
            "fps_out": 120,
            "fps_out_min": 105,
            "ft_out": 8.33,
            "fg_active": True,
        }
        telemetry = VulkanFrameProvider.parse_packet(json.dumps(payload))
        self.assertEqual(telemetry.fps_app, 60)
        self.assertEqual(telemetry.fps_out, 120)
        self.assertTrue(telemetry.fg_active)

    def test_fallback_fg_detection(self):
        # fg_active ausente: cálculo de fallback
        telemetry = VulkanFrameProvider.parse_packet(
            json.dumps({"fps_app": 60, "fps_out": 60})
        )
        self.assertFalse(telemetry.fg_active)

        telemetry = VulkanFrameProvider.parse_packet(
            json.dumps({"fps_app": 60, "fps_out": 120})
        )
        self.assertTrue(telemetry.fg_active)

    def test_fps_min_defaults_and_negative_clamping(self):
        default_frame = FrameTelemetry()
        self.assertEqual(default_frame.fps_app_min, 0)
        self.assertEqual(default_frame.fps_out_min, 0)
        self.assertEqual(default_frame.fps_app, 0)
        self.assertEqual(default_frame.fps_out, 0)
        self.assertEqual(default_frame.ft_app, 0.0)
        self.assertEqual(default_frame.ft_out, 0.0)
        self.assertFalse(default_frame.fg_active)

        # Campos omitidos resultam em 0
        telemetry = VulkanFrameProvider.parse_packet(
            json.dumps({"fps_app": 60, "fps_out": 60})
        )
        self.assertEqual(telemetry.fps_app_min, 0)
        self.assertEqual(telemetry.fps_out_min, 0)

        # Valores negativos legados (ex.: -1) normalizados para 0
        telemetry = VulkanFrameProvider.parse_packet(
            json.dumps({
                "fps_app": 60,
                "fps_app_min": -1,
                "fps_out": 60,
                "fps_out_min": -5,
            })
        )
        self.assertEqual(telemetry.fps_app_min, 0)
        self.assertEqual(telemetry.fps_out_min, 0)


class TestVulkanComponentMonitor(unittest.TestCase):
    """Recepção UDP real através de ComponentMonitor."""

    PORT = 19881

    def setUp(self):
        self.monitor = None
        self.component = None
        self.sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def tearDown(self):
        if self.component is not None:
            self.component.stop()
        self.sender.close()

    def _start_component(self, idle_timeout=2.0):
        self.monitor = VulkanFrameProvider(port=self.PORT)
        self.component = ComponentMonitor.listening("frame", self.monitor, idle_timeout=idle_timeout)
        self.component.start()
        return self.component

    def _send(self, payload):
        self.sender.sendto(
            json.dumps(payload).encode("utf-8"), ("127.0.0.1", self.PORT)
        )

    def _wait_telemetry(self, predicate, timeout=1.0):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            last = self.component.get_telemetry()
            if predicate(last):
                return last
            time.sleep(0.01)
        self.fail(f"telemetry condition not met within {timeout}s; last={last!r}")

    def test_udp_reception(self):
        self._start_component()
        self._send({
            "fps_app": 60,
            "fps_app_min": 50,
            "ft_app": 16.67,
            "fps_out": 120,
            "fps_out_min": 100,
            "ft_out": 8.33,
            "fg_active": True,
        })
        telemetry = self._wait_telemetry(lambda t: t["fps_app"] == 60)
        self.assertEqual(telemetry["fps_out"], 120)
        self.assertEqual(telemetry["fps_app_min"], 50)
        self.assertEqual(telemetry["fps_out_min"], 100)
        self.assertAlmostEqual(telemetry["ft_app"], 16.67, places=2)
        self.assertAlmostEqual(telemetry["ft_out"], 8.33, places=2)
        self.assertTrue(telemetry["fg_active"])
        self.assertEqual(set(telemetry), TELEMETRY_KEYS)

    def test_idle_timeout_returns_zero_payload_without_warning(self):
        self._start_component(idle_timeout=0.15)
        self._send({"fps_app": 60, "fps_out": 60, "fg_active": False})
        self._wait_telemetry(lambda t: t["fps_app"] == 60)

        with self.assertNoLogs("hardware_monitor.component_monitor", level=logging.WARNING):
            time.sleep(0.25)
            self.assertEqual(
                self.component.get_telemetry(), asdict(FrameTelemetry())
            )

    def test_concurrent_updates_and_reads(self):
        self._start_component()
        errors = []

        def reader():
            try:
                for _ in range(50):
                    telemetry = self.component.get_telemetry()
                    self.assertEqual(set(telemetry), TELEMETRY_KEYS)
                    self.assertIsInstance(telemetry["fps_app"], int)
                    self.assertIsInstance(telemetry["fg_active"], bool)
                    time.sleep(0.002)
            except Exception as exc:  # noqa: BLE001 - propagado para o teste
                errors.append(exc)

        reader_thread = threading.Thread(target=reader, name="reader")
        reader_thread.start()
        try:
            for i in range(1, 25):
                self._send({
                    "fps_app": 60 + i,
                    "fps_app_min": 50 + i,
                    "ft_app": 1000.0 / (60 + i),
                    "fps_out": 120 + i,
                    "fps_out_min": 100 + i,
                    "ft_out": 1000.0 / (120 + i),
                    "fg_active": True,
                })
        finally:
            reader_thread.join(timeout=3.0)
        self.assertFalse(reader_thread.is_alive())
        self.assertEqual(errors, [])


class TestVulkanEnvConfig(unittest.TestCase):

    def test_hardware_monitor_default_provider(self):
        hw_mon = HardwareMonitor(DaemonConfig())
        try:
            component = hw_mon.components["frame"]
            self.assertIsInstance(component, ComponentMonitor)
            self.assertIsInstance(component.provider, VulkanFrameProvider)
        finally:
            hw_mon.stop()

    def test_env_var_port_override(self):
        with mock.patch.dict(
            os.environ, {"MONTRICS_LAYER_PORT": "19891"}, clear=False
        ):
            mon = VulkanFrameProvider()
            try:
                self.assertEqual(mon.port, 19891)
                # Sem thread nem socket na instanciação
                self.assertIsNone(mon.sock)
            finally:
                mon.close()

    def test_daemon_config_ignores_unknown_device_keys(self):
        config = DaemonConfig.from_dict({
            "device": {
                "temp_unit": "F",
                "mem_unit": "MB",
                "freq_unit": "GHz",
                "serial_port": "/dev/ttyUSB0",
            },
        })
        self.assertFalse(hasattr(config.device, "temp_unit"))
        self.assertFalse(hasattr(config.device, "mem_unit"))
        self.assertFalse(hasattr(config.device, "freq_unit"))
        self.assertEqual(config.device.serial_port, "/dev/ttyUSB0")


if __name__ == "__main__":
    unittest.main()
