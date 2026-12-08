from types import SimpleNamespace
from unittest.mock import patch

from config.manager import ConfigManager
from config.models import DaemonConfig
from hardware_monitor.net.linux import LinuxNetProvider


def _nic(rx: int, tx: int):
    return SimpleNamespace(bytes_recv=rx, bytes_sent=tx)


def test_config_manager_serializes_and_loads_net_interface_list(tmp_path):
    cfg_path = tmp_path / "config.toml"
    mgr = ConfigManager(str(cfg_path))
    cfg = mgr.load()
    assert cfg.net_interface == []
    content = cfg_path.read_text(encoding="utf-8")
    assert "net_interface = []" in content

    cfg.net_interface = ["enp4s0", "wlp5s0"]
    mgr.save(cfg)
    reloaded = mgr.load()
    assert reloaded.net_interface == ["enp4s0", "wlp5s0"]


def test_daemon_config_normalizes_single_string_net_interface():
    cfg = DaemonConfig.from_dict({"net_interface": "enp4s0"})
    assert cfg.net_interface == ["enp4s0"]


def test_net_provider_warns_and_returns_zero_when_unconfigured(caplog):
    counters = {"lo": _nic(100, 100), "enp4s0": _nic(1000, 500), "docker0": _nic(50, 50)}
    with patch("hardware_monitor.net.linux.psutil.net_io_counters", return_value=counters):
        with caplog.at_level("WARNING", logger="hardware_monitor.net.linux"):
            provider = LinuxNetProvider([])
            tel = provider.get_telemetry()

    assert tel.rx_bytes_per_sec == 0
    assert tel.tx_bytes_per_sec == 0
    assert "net_interface is not configured" in caplog.text
    assert "enp4s0" in caplog.text


def test_net_provider_sums_only_configured_interfaces_ignoring_virtual():
    t0 = {
        "lo": _nic(1000, 1000),
        "docker0": _nic(5000, 5000),
        "tun0": _nic(8000, 8000),
        "enp4s0": _nic(100_000, 50_000),
        "wlp5s0": _nic(200_000, 20_000),
    }
    t1 = {
        "lo": _nic(999_999, 999_999),
        "docker0": _nic(500_000, 500_000),
        "tun0": _nic(800_000, 800_000),
        "enp4s0": _nic(304_800, 101_200),  # +204800 rx, +51200 tx
        "wlp5s0": _nic(302_400, 71_200),   # +102400 rx, +51200 tx
    }

    with patch("hardware_monitor.net.linux.psutil.net_io_counters", side_effect=[t0, t1]), \
         patch("hardware_monitor.net.linux.time.monotonic", side_effect=[10.0, 12.0]):
        provider = LinuxNetProvider(["enp4s0", "wlp5s0"])
        tel = provider.get_telemetry()

    # Over 2.0s: rx delta = 307200 -> 153600 B/s; tx delta = 102400 -> 51200 B/s
    assert tel.rx_bytes_per_sec == 153600
    assert tel.tx_bytes_per_sec == 51200


def test_net_provider_handles_counter_reset_and_missing_interface():
    t0 = {"enp4s0": _nic(500_000, 200_000)}
    t1 = {"enp4s0": _nic(1_000, 500)}  # counter reset -> delta clamped to 0
    t2 = {}  # interface temporarily down/missing
    t3 = {"enp4s0": _nic(10_000, 5_000)}  # re-establishes baseline
    t4 = {"enp4s0": _nic(20_240, 10_120)}  # +10240 rx, +5120 tx over 1.0s

    with patch("hardware_monitor.net.linux.psutil.net_io_counters", side_effect=[t0, t1, t2, t3, t4]), \
         patch("hardware_monitor.net.linux.time.monotonic", side_effect=[0.0, 1.0, 2.0, 3.0, 4.0]):
        provider = LinuxNetProvider(["enp4s0"])
        tel_reset = provider.get_telemetry()
        tel_missing = provider.get_telemetry()
        tel_rebaseline = provider.get_telemetry()
        tel_recovered = provider.get_telemetry()

    assert tel_reset.rx_bytes_per_sec == 0
    assert tel_reset.tx_bytes_per_sec == 0
    assert tel_missing.rx_bytes_per_sec == 0
    assert tel_rebaseline.rx_bytes_per_sec == 0
    assert tel_recovered.rx_bytes_per_sec == 10240
    assert tel_recovered.tx_bytes_per_sec == 5120
