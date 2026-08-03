from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config


def test_hardware_yaml_has_lidar_default_mock_and_alert_mock() -> None:
    config = load_config(ROOT / "configs" / "hardware.yaml")
    assert config["lidar"]["enabled"] is True
    assert config["lidar"]["mode"] == "mock"
    assert config["lidar"]["type"] == "tmini_plus"
    assert config["alert"]["mode"] == "mock"


def test_stable_camera_and_yolo_config_unchanged() -> None:
    config = load_config(ROOT / "configs" / "hardware.yaml")
    assert config["cameras"]["front_main"]["device"] == "/dev/video4"
    assert config["cameras"]["rear_left"]["device"] == "/dev/video0"
    assert config["cameras"]["rear_right"]["device"] == "/dev/video2"
    assert config["cameras"]["front_main"]["mode"] == "real"
    assert config["cameras"]["rear_left"]["mode"] == "real"
    assert config["cameras"]["rear_right"]["mode"] == "real"
    assert config["yolo"]["mode"] == "real"
    assert "person" in config["yolo"].get("allowed_classes", [])
    assert config["imu"]["mode"] == "mock"
    assert config["tof"]["mode"] == "mock"
    assert config["radar"]["mode"] == "mock"
    assert config["voice"]["mode"] == "mock"
