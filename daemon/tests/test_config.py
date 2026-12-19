import pytest
import yaml

from montrics_daemon.config.manager import CONFIG_PATH, ConfigManager
from montrics_daemon.config.models import DaemonConfig, DeviceConfig, default_monitors


def test_default_config_path_is_yml():
    assert CONFIG_PATH.endswith("config.yml")


def test_device_config_layout_file_defaults_to_daemon_layout():
    assert DeviceConfig().layout_file == "device-layout/default_320x240/layout.yml"


def test_config_manager_creates_default_yaml_on_first_run(tmp_path):
    cfg_path = tmp_path / "Montrics" / "config.yml"
    mgr = ConfigManager(str(cfg_path))

    cfg = mgr.load()

    assert cfg_path.exists()
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert raw["device"]["baud_rate"] == 460800
    assert raw["device"]["poll_interval"] == 1000
    assert raw["device"]["layout_file"] == "device-layout/default_320x240/layout.yml"
    assert raw["hardware"]["poll_interval"] == 500
    assert raw["hardware"]["stale_timeout"] == 2000
    assert raw["monitors"] == default_monitors()
    assert raw["monitors"]["gpu"] == {"type": "gpu", "gpu_id": ""}
    assert raw["monitors"]["net"] == {"type": "network", "interfaces": []}
    assert raw["monitors"]["frame"] == {"type": "frame_udp", "port": 9881}
    assert cfg.monitors == default_monitors()


def test_config_manager_saves_and_loads_dynamic_monitors(tmp_path):
    cfg_path = tmp_path / "config.yml"
    mgr = ConfigManager(str(cfg_path))
    cfg = DaemonConfig.from_dict(
        {
            "device": {"serial_port": "/dev/ttyUSB0", "screen_rotation": "portrait"},
            "hardware": {"poll_interval": 250, "stale_timeout": 3000},
            "monitors": {
                "cpu0": {"type": "cpu", "socket_id": 0},
                "cpu1": {"type": "cpu", "socket_id": 1},
                "gpu_dgpu": {"type": "gpu", "gpu_id": "0000:03:00.0"},
                "wan": {"type": "network", "interfaces": "enp4s0"},
            },
        }
    )

    mgr.save(cfg)
    reloaded = mgr.load()

    assert reloaded.device.serial_port == "/dev/ttyUSB0"
    assert reloaded.device.screen_rotation == "portrait"
    assert reloaded.hardware.poll_interval == 250
    assert reloaded.hardware.stale_timeout == 3000
    assert list(reloaded.monitors.keys()) == ["cpu0", "cpu1", "gpu_dgpu", "wan"]
    assert reloaded.monitors["gpu_dgpu"]["type"] == "gpu"
    assert reloaded.monitors["wan"]["type"] == "network"
    assert reloaded.monitors["wan"]["interfaces"] == ["enp4s0"]


def test_config_manager_invalid_yaml_falls_back_to_default(tmp_path):
    cfg_path = tmp_path / "config.yml"
    cfg_path.write_text("device: [unclosed\n", encoding="utf-8")

    cfg = ConfigManager(str(cfg_path)).load()

    assert cfg.device.baud_rate == 460800
    assert cfg.monitors == default_monitors()


@pytest.mark.parametrize("bad_id", ["gpu.0", "type", "_status", "1cpu", "bad-id", ""])
def test_daemon_config_rejects_invalid_or_reserved_monitor_id(bad_id, tmp_path):
    cfg_path = tmp_path / "config.yml"
    cfg_path.write_text(
        yaml.safe_dump({"monitors": {bad_id: {"type": "cpu"}}}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        ConfigManager(str(cfg_path)).load()


def test_daemon_config_rejects_unknown_monitor_type(tmp_path):
    cfg_path = tmp_path / "config.yml"
    cfg_path.write_text(
        yaml.safe_dump({"monitors": {"disk": {"type": "nvme_temp"}}}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unsupported type"):
        ConfigManager(str(cfg_path)).load()


def test_default_monitors_frame_is_frame_udp():
    assert default_monitors()["frame"] == {"type": "frame_udp", "port": 9881}


def test_daemon_config_rejects_vulkan_frame_monitor_type(tmp_path):
    cfg_path = tmp_path / "config.yml"
    cfg_path.write_text(
        yaml.safe_dump({"monitors": {"frame": {"type": "vulkan_frame", "port": 9881}}}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unsupported type"):
        ConfigManager(str(cfg_path)).load()


def test_daemon_config_ignores_unknown_device_keys():
    config = DaemonConfig.from_dict({
        "device": {
            "temp_unit": "F",
            "mem_unit": "MB",
            "freq_unit": "GHz",
            "serial_port": "/dev/ttyUSB0",
        },
    })
    assert not hasattr(config.device, "temp_unit")
    assert not hasattr(config.device, "mem_unit")
    assert not hasattr(config.device, "freq_unit")
    assert config.device.serial_port == "/dev/ttyUSB0"
