from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.alert.alert_policy import build_alert_command
from visionguard.fusion.types import SpatialAwarenessState


def test_front_danger_both_motors_and_buzzer() -> None:
    state = SpatialAwarenessState(time.time(), risk_level="DANGER", nearest_obstacle_zone="front", reasons=["front clearance 0.6m"])
    cmd = build_alert_command(state)
    assert cmd.left_motor_strength > 0.8
    assert cmd.right_motor_strength > 0.8
    assert cmd.buzzer_enabled


def test_rear_left_warning_left_motor() -> None:
    state = SpatialAwarenessState(time.time(), risk_level="WARNING", nearest_obstacle_zone="rear_left", reasons=["rear_left obstacle"])
    cmd = build_alert_command(state)
    assert cmd.left_motor_strength > cmd.right_motor_strength
    assert cmd.pattern in {"left_pulse", "rear_left"}


def test_rear_right_warning_right_motor() -> None:
    state = SpatialAwarenessState(time.time(), risk_level="WARNING", nearest_obstacle_zone="rear_right", reasons=["rear_right obstacle"])
    cmd = build_alert_command(state)
    assert cmd.right_motor_strength > cmd.left_motor_strength
    assert cmd.pattern in {"right_pulse", "rear_right"}


def test_quiet_suppresses_buzzer() -> None:
    state = SpatialAwarenessState(time.time(), risk_level="DANGER", nearest_obstacle_zone="front", voice_command="quiet", reasons=["quiet test"])
    cmd = build_alert_command(state)
    assert not cmd.buzzer_enabled



def test_safe_alert_off() -> None:
    state = SpatialAwarenessState(time.time(), risk_level="SAFE", stable_risk_level="SAFE", reasons=["clear"])
    cmd = build_alert_command(state)
    assert cmd.pattern == "off"
    assert cmd.left_motor_strength == 0.0
    assert cmd.right_motor_strength == 0.0
    assert not cmd.buzzer_enabled
