from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.simulation.scripted_scenario import ScriptedScenario


def test_scripted_scenario_phases() -> None:
    scenario = ScriptedScenario(start_time=1000.0)
    expected = [
        (1.0, "SAFE"),
        (6.0, "NOTICE"),
        (11.0, "WARNING"),
        (16.0, "DANGER"),
        (22.0, "ACK"),
        (27.0, "RECOVERY"),
    ]
    for elapsed, phase in expected:
        sample = scenario.sample(elapsed, 1280, 720)
        assert sample.phase == phase
        assert sample.imu is not None
        assert sample.tof.valid
        assert isinstance(sample.detections, list)


def test_scripted_scenario_fusion_risks() -> None:
    scenario = ScriptedScenario(start_time=1000.0)
    fusion = RiskFusion({
        "warning_distance_m": 2.0,
        "danger_distance_m": 1.0,
        "ttc_warning_s": 3.0,
        "ttc_danger_s": 1.5,
        "smoothing_alpha": 0.35,
        "yolo_near_distance_m": 4.0,
    })
    safe = scenario.sample(1.0, 1280, 720)
    safe_state = fusion.update(safe.tof, safe.radar, safe.detections, safe.imu, safe.voice, fps=20)
    assert safe_state.risk_level == "SAFE"

    notice = scenario.sample(6.0, 1280, 720)
    notice_state = fusion.update(notice.tof, notice.radar, notice.detections, notice.imu, notice.voice, fps=20)
    assert notice_state.risk_level in {"NOTICE", "WARNING"}

    danger = scenario.sample(17.0, 1280, 720)
    danger_state = fusion.update(danger.tof, danger.radar, danger.detections, danger.imu, danger.voice, fps=20)
    assert danger_state.risk_level == "DANGER"
