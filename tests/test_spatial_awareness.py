from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.fusion.spatial_awareness import compute_spatial_awareness, reset_spatial_awareness_history
from visionguard.imu.bno080 import euler_deg_to_quaternion
from visionguard.lidar.mock_lidar import generate_mock_scan, summarize_scan
from visionguard.types import Detection, ImuData, RadarData, TofData, VoiceCommand


def _imu(yaw: float = 0.0) -> ImuData:
    qx, qy, qz, qw = euler_deg_to_quaternion(0.0, 0.0, yaw)
    return ImuData(time.time(), 0.0, 0.0, yaw, qw, qx, qy, qz, 0.0, 0.0, 9.81, 0.0, 0.0, 0.0)


def test_front_obstacle_warning_or_danger() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("front_obstacle", elapsed_s=12.0))
    state = compute_spatial_awareness([], summary, _imu(), config={"danger_distance_m": 1.0, "warning_distance_m": 2.0, "notice_distance_m": 3.5})
    assert state.risk_level in {"WARNING", "DANGER"}
    assert state.nearest_obstacle_zone in {"front", "front_left", "front_right"}


def test_rear_left_obstacle_zone() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("rear_left_vehicle_approaching", elapsed_s=14.0))
    state = compute_spatial_awareness([], summary, _imu(), config={"danger_distance_m": 1.0, "warning_distance_m": 2.0, "notice_distance_m": 3.5})
    assert state.nearest_obstacle_zone == "rear_left"
    assert state.risk_level in {"WARNING", "DANGER"}


def test_clear_scan_safe_or_notice() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    state = compute_spatial_awareness([], summary, _imu(), config={"danger_distance_m": 1.0, "warning_distance_m": 2.0, "notice_distance_m": 3.5})
    assert state.risk_level in {"SAFE", "NOTICE"}


def test_voice_stop_reason() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    state = compute_spatial_awareness([], summary, _imu(), voice_state=VoiceCommand(time.time(), "stop", 0.9), config={})
    assert state.risk_level == "DANGER"
    assert any("voice command stop" in reason for reason in state.reasons)


def test_yolo_with_close_front_lidar() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("front_person_close", elapsed_s=12.0))
    detections = [Detection(0, "person", 0.8, 10, 10, 100, 200, None)]
    state = compute_spatial_awareness(detections, summary, _imu(), config={})
    assert state.risk_level in {"WARNING", "DANGER"}
    assert state.yolo_primary_class == "person"



def test_yolo_person_only_lidar_far_notice() -> None:
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    detections = [Detection(0, "person", 0.9, 10, 10, 100, 200, None)]
    state = compute_spatial_awareness(detections, summary, _imu(), config={})
    assert state.raw_risk_level == "NOTICE"
    assert state.risk_score < 50


def test_voice_quiet_reason_and_alert_policy_suppresses_buzzer() -> None:
    from visionguard.alert.alert_policy import build_alert_command
    reset_spatial_awareness_history()
    summary = summarize_scan(generate_mock_scan("sudden_front_obstacle", elapsed_s=3.0))
    state = compute_spatial_awareness([], summary, _imu(), voice_state=VoiceCommand(time.time(), "quiet", 1.0), config={})
    cmd = build_alert_command(state, voice_command="quiet")
    assert any("quiet" in reason for reason in state.reasons)
    assert not cmd.buzzer_enabled
    assert cmd.led_enabled or cmd.left_motor_strength > 0 or cmd.right_motor_strength > 0


def test_risk_hysteresis_holds_downgrade_briefly() -> None:
    reset_spatial_awareness_history()
    danger_summary = summarize_scan(generate_mock_scan("sudden_front_obstacle", elapsed_s=3.0))
    danger_state = compute_spatial_awareness([], danger_summary, _imu(), config={"downgrade_hold_s": 99.0})
    assert danger_state.stable_risk_level == "DANGER"
    clear_summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    clear_state = compute_spatial_awareness([], clear_summary, _imu(), config={"downgrade_hold_s": 99.0})
    assert clear_state.raw_risk_level in {"SAFE", "NOTICE"}
    assert clear_state.stable_risk_level == "DANGER"


def test_lidar_clear_ignores_legacy_mock_tof_radar_by_default() -> None:
    reset_spatial_awareness_history()
    ts = time.time()
    summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    tof = TofData(ts, 0.4, 400, 100, True)
    radar = RadarData(ts, True, True, False, 0.5, None, 90, None)
    config = {
        "danger_distance_m": 1.0,
        "warning_distance_m": 2.0,
        "notice_distance_m": 3.5,
        "legacy_fusion": {"enabled": False, "allow_mock_risk": False},
        "tof": {"mode": "mock"},
        "radar": {"mode": "mock"},
    }
    state = compute_spatial_awareness([], summary, _imu(), tof_state=tof, radar_state=radar, config=config)
    assert state.raw_risk_level in {"SAFE", "NOTICE"}
    assert state.stable_risk_level in {"SAFE", "NOTICE"}
    assert not any("legacy TOF" in reason or "legacy radar" in reason for reason in state.reasons)


def test_legacy_mock_tof_can_drive_risk_when_explicitly_enabled() -> None:
    reset_spatial_awareness_history()
    ts = time.time()
    summary = summarize_scan(generate_mock_scan("clear_room", elapsed_s=1.0))
    tof = TofData(ts, 0.4, 400, 100, True)
    config = {
        "legacy_fusion": {"enabled": True, "allow_mock_risk": True},
        "tof": {"mode": "mock"},
        "radar": {"mode": "mock"},
    }
    state = compute_spatial_awareness([], summary, _imu(), tof_state=tof, config=config)
    assert state.raw_risk_level == "DANGER"
    assert any("legacy TOF" in reason for reason in state.reasons)
