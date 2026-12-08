import json
import os
import socket
import sys
import time
import unittest

# Ensure service path is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.models import DaemonConfig
from hardware_monitor.frame.core import FrameTelemetry
from hardware_monitor.frame.vulkan_layer import VulkanFrameMonitor
from hardware_monitor.hardware_monitor import HardwareMonitor


class TestVulkanFrameMonitor(unittest.TestCase):

    def setUp(self):
        # Use a dynamic test port
        self.test_port = 19881
        self.monitor = VulkanFrameMonitor(port=self.test_port)
        self.sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def tearDown(self):
        self.monitor.stop()
        self.sender.close()

    def _send_payload(self, payload_dict: dict):
        data = json.dumps(payload_dict).encode("utf-8")
        self.sender.sendto(data, ("127.0.0.1", self.test_port))
        time.sleep(0.05)  # Allow receive thread to process

    def test_udp_telemetry_comma_decimal_fallback(self):
        # Payload com vírgula decimal como o gerado sob locale pt_BR ("char 42" error)
        raw = b'{"fps_app":3,"fps_app_min":1,"ft_app":603,68,"fps_out":3,"fps_out_min":1,"ft_out":603,68,"fg_active":false}'
        self.sender.sendto(raw, ("127.0.0.1", self.test_port))
        time.sleep(0.05)
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app, 3)
        self.assertAlmostEqual(telemetry.ft_app, 603.68, places=2)
        self.assertEqual(telemetry.fps_out, 3)
        self.assertAlmostEqual(telemetry.ft_out, 603.68, places=2)

    def test_udp_telemetry_normal_rendering(self):
        # Normal game rendering: 60 FPS in and 60 FPS out, fg_active=false
        payload = {
            "fps_app": 60,
            "fps_app_min": 55,
            "ft_app": 16.66,
            "fps_out": 60,
            "fps_out_min": 55,
            "ft_out": 16.66,
            "fg_active": False,
        }
        self._send_payload(payload)
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app, 60)
        self.assertEqual(telemetry.fps_out, 60)
        self.assertFalse(telemetry.fg_active)

    def test_udp_telemetry_sudden_framerate_transition_no_fg(self):
        # Sudden FPS drop: e.g. from 140 to 40 FPS, without Frame Generation
        payload = {
            "fps_app": 40,
            "fps_app_min": 35,
            "ft_app": 25.00,
            "fps_out": 40,
            "fps_out_min": 35,
            "ft_out": 25.00,
            "fg_active": False,
        }
        self._send_payload(payload)
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app, 40)
        self.assertEqual(telemetry.fps_out, 40)
        self.assertFalse(telemetry.fg_active)

        # Sudden FPS jump: e.g. from 40 to 140 FPS
        payload_jump = {
            "fps_app": 140,
            "fps_app_min": 120,
            "ft_app": 7.14,
            "fps_out": 140,
            "fps_out_min": 120,
            "ft_out": 7.14,
            "fg_active": False,
        }
        self._send_payload(payload_jump)
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app, 140)
        self.assertEqual(telemetry.fps_out, 140)
        self.assertFalse(telemetry.fg_active)

    def test_udp_telemetry_frame_generation_active(self):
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
        self._send_payload(payload)
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app, 60)
        self.assertEqual(telemetry.fps_out, 120)
        self.assertTrue(telemetry.fg_active)

    def test_fallback_fg_detection(self):
        # When fg_active is not present in payload, fallback calculation is used
        payload_no_fg = {
            "fps_app": 100,
            "fps_out": 103,  # Minor delta, not FG
        }
        self._send_payload(payload_no_fg)
        telemetry = self.monitor.get_telemetry()
        self.assertFalse(telemetry.fg_active)

        payload_with_fg = {
            "fps_app": 60,
            "fps_out": 120,  # 2x ratio and >= app + 8
        }
        self._send_payload(payload_with_fg)
        telemetry = self.monitor.get_telemetry()
        self.assertTrue(telemetry.fg_active)

    def test_fps_min_defaults_and_negative_clamping(self):
        default_frame = FrameTelemetry()
        self.assertEqual(default_frame.fps_app_min, 0)
        self.assertEqual(default_frame.fps_out_min, 0)

        initial = self.monitor.get_telemetry()
        self.assertEqual(initial.fps_app_min, 0)
        self.assertEqual(initial.fps_out_min, 0)

        # Campos omitidos devem resultar em 0
        self._send_payload({"fps_app": 60, "fps_out": 60})
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app_min, 0)
        self.assertEqual(telemetry.fps_out_min, 0)

        # Valores negativos legados (ex.: -1) devem ser normalizados para 0
        self._send_payload({
            "fps_app": 60,
            "fps_app_min": -1,
            "fps_out": 60,
            "fps_out_min": -5,
        })
        telemetry = self.monitor.get_telemetry()
        self.assertEqual(telemetry.fps_app_min, 0)
        self.assertEqual(telemetry.fps_out_min, 0)

    def test_timeout_resets_fps_min_to_zero(self):
        self._send_payload({
            "fps_app": 60,
            "fps_app_min": 48,
            "ft_app": 16.67,
            "fps_out": 120,
            "fps_out_min": 95,
            "ft_out": 8.33,
            "fg_active": True,
        })
        active = self.monitor.get_telemetry()
        self.assertEqual(active.fps_app_min, 48)
        self.assertEqual(active.fps_out_min, 95)

        with self.monitor._lock:
            self.monitor.last_update = time.time() - 2.5

        expired = self.monitor.get_telemetry()
        self.assertEqual(expired.fps_app, 0)
        self.assertEqual(expired.fps_app_min, 0)
        self.assertEqual(expired.ft_app, 0.0)
        self.assertEqual(expired.fps_out, 0)
        self.assertEqual(expired.fps_out_min, 0)
        self.assertEqual(expired.ft_out, 0.0)
        self.assertFalse(expired.fg_active)

    def test_hardware_monitor_default_provider(self):
        os.environ["MONTRICS_LAYER_PORT"] = "19882"
        try:
            config = DaemonConfig()
            hw_mon = HardwareMonitor(config)
            self.assertIsInstance(hw_mon.frame, VulkanFrameMonitor)
            hw_mon.stop()
        finally:
            del os.environ["MONTRICS_LAYER_PORT"]

    def test_daemon_config_ignores_legacy_keys(self):
        config = DaemonConfig.from_dict({
            "frame_source": "mangohud",
            "temp_unit": "F",
            "mem_unit": "MB",
            "freq_unit": "GHz",
            "device_serial_port": "/dev/ttyUSB0",
        })
        self.assertFalse(hasattr(config, "frame_source"))
        self.assertFalse(hasattr(config, "temp_unit"))
        self.assertFalse(hasattr(config, "mem_unit"))
        self.assertFalse(hasattr(config, "freq_unit"))
        self.assertEqual(config.device_serial_port, "/dev/ttyUSB0")

    def test_concurrent_udp_updates_and_reads_are_thread_safe(self):
        import threading

        errors = []

        def reader():
            try:
                for _ in range(50):
                    t = self.monitor.get_telemetry()
                    self.assertIsInstance(t.fps_app, int)
                    self.assertIsInstance(t.fg_active, bool)
                    time.sleep(0.002)
            except Exception as exc:
                errors.append(exc)

        t_reader = threading.Thread(target=reader)
        t_reader.start()
        for i in range(1, 25):
            self._send_payload({
                "fps_app": 60 + i,
                "fps_app_min": 50 + i,
                "ft_app": 1000.0 / (60 + i),
                "fps_out": 120 + i,
                "fps_out_min": 100 + i,
                "ft_out": 1000.0 / (120 + i),
                "fg_active": True,
            })
        t_reader.join(timeout=3.0)
        self.assertEqual(errors, [])

    def test_env_var_port_override(self):
        os.environ["MONTRICS_LAYER_PORT"] = "9999"
        try:
            mon = VulkanFrameMonitor()
            self.assertEqual(mon.port, 9999)
            mon.stop()
        finally:
            del os.environ["MONTRICS_LAYER_PORT"]


if __name__ == "__main__":
    unittest.main()
