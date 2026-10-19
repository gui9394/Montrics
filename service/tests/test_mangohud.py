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
        config = DaemonConfig()
        hw_mon = HardwareMonitor(config, frame_monitor=MangoHudFrameMonitor())
        self.assertIsInstance(hw_mon.frame, MangoHudFrameMonitor)
        hw_mon.frame.stop()


if __name__ == "__main__":
    unittest.main()
