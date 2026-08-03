#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.fusion.g60_context import evaluate_g60_context
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator
from visionguard.fusion.rc6_multisensor_fusion import fuse_rc6


def main() -> int:
    cases = [
        ("base OK + H30 OK + G60 no-fix", case1),
        ("base OK + H30 WARN + G60 no-fix", case2),
        ("base WARNING + H30 OK + G60 FAST fix", case3),
        ("base OK + H30 OK + G60 FAST fix", case4),
        ("base DANGER + G60 no-fix", case5),
        ("H30 yaw display only", case6),
    ]
    all_pass = True
    for name, fn in cases:
        ok, details = fn()
        all_pass = all_pass and ok
        print(f"{name}: {'PASS' if ok else 'FAIL'} {details}")
    print(f"SUMMARY all_pass={all_pass}")
    return 0 if all_pass else 1


def h30(pitch: float, roll: float, yaw: float = 0.0):
    ev = H30PoseRiskEvaluator(debounce_seconds=0.0)
    return ev.evaluate(pitch_deg=pitch, roll_deg=roll, yaw_deg=yaw, valid=True, accel_norm=9.8, quat_norm=1.0, timestamp_s=1.0, fusion_allowed=True, alert_allowed=False)


def g60(fix: bool, speed: float | None = None, sats: int = 8, hdop: float = 1.0):
    state = SimpleNamespace(serial_opened=True, stale=False, fix_valid=fix, speed_mps=speed, fix_quality=1 if fix else 0, hdop=hdop, num_satellites=sats, satellites_in_view=sats)
    return evaluate_g60_context(state, enable_g60_context=True, enable_g60_fusion=True, enable_g60_alerts=False)


def case1():
    r = fuse_rc6(base_risk_status="OK", h30_pose_result=h30(0, 0), g60_context_result=g60(False), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.final_risk_status == "OK" and r.g60_no_fix_no_risk, r


def case2():
    r = fuse_rc6(base_risk_status="OK", h30_pose_result=h30(30, 0), g60_context_result=g60(False), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.final_risk_status == "WARNING" and "H30_POSE_WARN" in r.risk_sources, r


def case3():
    r = fuse_rc6(base_risk_status="WARNING", h30_pose_result=h30(0, 0), g60_context_result=g60(True, 7.0), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.final_risk_status == "WARNING" and r.final_risk_score > 0.5 and "G60_FAST_CONTEXT" in r.risk_sources, r


def case4():
    r = fuse_rc6(base_risk_status="OK", h30_pose_result=h30(0, 0), g60_context_result=g60(True, 7.0), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.final_risk_status == "OK" and r.final_risk_score == 0.0, r


def case5():
    r = fuse_rc6(base_risk_status="DANGER", h30_pose_result=h30(0, 0), g60_context_result=g60(False), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.final_risk_status == "DANGER" and r.final_risk_score == 1.0, r


def case6():
    r = fuse_rc6(base_risk_status="OK", h30_pose_result=h30(0, 0, yaw=170.0), g60_context_result=g60(False), enable_h30_fusion=True, enable_g60_context=True, enable_g60_fusion=True)
    return r.h30_yaw_display_only and r.h30_pose_score == 0.0, r


if __name__ == "__main__":
    raise SystemExit(main())
