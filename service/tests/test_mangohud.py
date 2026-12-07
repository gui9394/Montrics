import os
import socket
import sys
import tempfile
import time
import unittest

# Ensure service path is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.models import DaemonConfig
from hardware_monitor.frame.mangohud import MangoHudFrameMonitor
from hardware_monitor.hardware_monitor import HardwareMonitor


class TestMangoHudFrameMonitor(unittest.TestCase):

    def test_csv_log_parsing(self):
        with tempfile.NamedTemporaryFile("w+", prefix="SSFIV_", suffix=".csv", delete=False) as tmp:
            tmp.write("os,cpu,gpu\nLinux,CPU,GPU\nfps,frametime,cpu_load,gpu_load\n60.17,16.66,25,50\n")
            tmp_path = tmp.name

        try:
            # Re-route glob to find our temp CSV
            monitor = MangoHudFrameMonitor()
            # Manually inject csv file parsing
            import glob
            old_glob = glob.glob
            glob.glob = lambda pattern: [tmp_path] if "MangoHud" in pattern else []

            try:
                time.sleep(0.6)
                telemetry = monitor.get_telemetry()
                self.assertEqual(telemetry.fps_app, 60)
                self.assertAlmostEqual(telemetry.ft_app, 16.66, places=2)
            finally:
                glob.glob = old_glob
                monitor.stop()
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_hardware_monitor_provider_selection(self):
        config = DaemonConfig(frame_source="mangohud")
        hw_mon = HardwareMonitor(config)
        self.assertIsInstance(hw_mon.frame, MangoHudFrameMonitor)
        hw_mon.stop()

    def test_concurrent_updates_and_reads_are_thread_safe(self):
        import threading

        monitor = MangoHudFrameMonitor()
        errors = []

        def writer():
            try:
                for i in range(1, 50):
                    monitor._update_metrics(
                        fps_app=60 + i,
                        ft_app=16.0,
                        fps_out=120 + i,
                        ft_out=8.0,
                        fg_active=True,
                    )
                    time.sleep(0.001)
            except Exception as exc:
                errors.append(exc)

        t_writer = threading.Thread(target=writer)
        t_writer.start()
        for _ in range(50):
            t = monitor.get_telemetry()
            self.assertIsInstance(t.fps_app, int)
            self.assertIsInstance(t.fps_out, int)
            time.sleep(0.001)
        t_writer.join(timeout=3.0)
        monitor.stop()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
