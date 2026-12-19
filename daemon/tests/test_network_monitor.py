from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import patch

from montrics_daemon.hardware_monitor.network.core import NetworkTelemetry, build_network_provider
from montrics_daemon.hardware_monitor.network.linux import LinuxNetworkProvider


def _nic(rx: int, tx: int):
    return SimpleNamespace(bytes_recv=rx, bytes_sent=tx)


def test_network_provider_warns_and_returns_zero_when_unconfigured(caplog):
    counters = {"lo": _nic(100, 100), "enp4s0": _nic(1000, 500), "docker0": _nic(50, 50)}
    with patch("montrics_daemon.hardware_monitor.network.linux.psutil.net_io_counters", return_value=counters):
        with caplog.at_level("WARNING", logger="montrics_daemon.hardware_monitor.network.linux"):
            provider = LinuxNetworkProvider([])
            tel = provider.read()

    assert tel.down == 0
    assert tel.up == 0
    assert "interfaces is not configured" in caplog.text
    assert "enp4s0" in caplog.text


def test_network_provider_sums_only_configured_interfaces_ignoring_virtual():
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

    with patch("montrics_daemon.hardware_monitor.network.linux.psutil.net_io_counters", side_effect=[t0, t1]), \
         patch("montrics_daemon.hardware_monitor.network.linux.time.monotonic", side_effect=[10.0, 12.0]):
        provider = build_network_provider(["enp4s0", "wlp5s0"])
        collected = provider.read()

    # Over 2.0s: rx delta = 307200 -> 153600 B/s = 150 KB/s; tx delta = 102400 -> 51200 B/s = 50 KB/s
    assert isinstance(collected, NetworkTelemetry)
    assert asdict(collected) == {"down": 150, "up": 50}
    assert collected.down == 150
    assert collected.up == 50
    assert provider.schema() == {"down": 0, "up": 0}


def test_network_provider_handles_counter_reset_and_missing_interface():
    t0 = {"enp4s0": _nic(500_000, 200_000)}
    t1 = {"enp4s0": _nic(1_000, 500)}  # counter reset -> delta clamped to 0
    t2 = {}  # interface temporarily down/missing
    t3 = {"enp4s0": _nic(10_000, 5_000)}  # re-establishes baseline
    t4 = {"enp4s0": _nic(20_240, 10_120)}  # +10240 rx, +5120 tx over 1.0s

    with patch("montrics_daemon.hardware_monitor.network.linux.psutil.net_io_counters", side_effect=[t0, t1, t2, t3, t4]), \
         patch("montrics_daemon.hardware_monitor.network.linux.time.monotonic", side_effect=[0.0, 1.0, 2.0, 3.0, 4.0]):
        provider = LinuxNetworkProvider(["enp4s0"])
        tel_reset = provider.read()
        tel_missing = provider.read()
        tel_rebaseline = provider.read()
        tel_recovered = provider.read()

    assert tel_reset.down == 0
    assert tel_reset.up == 0
    assert tel_missing.down == 0
    assert tel_rebaseline.down == 0
    assert tel_recovered.down == 10
    assert tel_recovered.up == 5
