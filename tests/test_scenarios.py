from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.simulation.scenarios import available_scenarios, get_scenario
from visionguard.types import CameraFrame, Detection, ImuData, RadarData, TofData, VoiceCommand

EXPECTED = {
    "safe_cruise",
    "pedestrian_close",
    "rear_vehicle_approaching",
    "blind_spot_bicycle",
    "sudden_obstacle",
    "voice_command_stop",
    "sensor_disagreement",
}


def test_scenario_names_exist() -> None:
    assert EXPECTED.issubset(set(available_scenarios()))


def test_each_scenario_generates_one_sample() -> None:
    for name in EXPECTED:
        sample = get_scenario(name).sample(1.0, frame_width=320, frame_height=240)
        assert sample.scenario == name
        assert isinstance(sample.imu, ImuData)
        assert isinstance(sample.tof, TofData)
        assert isinstance(sample.radar, RadarData)
        assert isinstance(sample.voice, VoiceCommand)
        assert isinstance(sample.front_main, CameraFrame)
        assert isinstance(sample.rear_left, CameraFrame)
        assert isinstance(sample.rear_right, CameraFrame)
        assert sample.front_main.frame.shape == (240, 320, 3)
        assert all(isinstance(det, Detection) for det in sample.detections)
