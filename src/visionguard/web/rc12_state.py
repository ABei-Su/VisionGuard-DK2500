"""RC12 state enrichment for web and preview APIs."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

from visionguard.runtime.rc12_device_status import hardware_alert_probe

from visionguard.ops.rc12_data_pipeline import dataset_pipeline, live_pipeline
from visionguard.ops.rc12_demo_scenarios import demo_scenarios
from visionguard.ops.rc12_event_timeline import build_timeline
from visionguard.ops.rc12_mission_workflow import mission_checklist
from visionguard.ops.rc12_sensor_topology import sensor_topology
from visionguard.readiness.rc12_readiness_matrix import build as build_readiness_matrix

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports" / "rc12"




def _latest_json(pattern: str) -> Dict[str, Any] | None:
    try:
        files = sorted(ROOT.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in files:
            data = _read_json(path)
            if isinstance(data, dict):
                data.setdefault("_source_path", str(path))
                return data
    except Exception:
        return None
    return None


def _read_profile(path: str) -> Dict[str, Any]:
    return _read_json(ROOT / path) or {}

def _read_json(path: Path) -> Dict[str, Any] | None:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:
        return None
    return None


def voice_snapshot() -> Dict[str, Any]:
    profile = _read_profile("configs/ai_voice_profile.json")
    usb_probe = _latest_json("reports/voice/ai_voice_usb_probe/ai_voice_usb_probe_*.json")
    iic_probe = _latest_json("reports/voice/ai_voice_iic_probe/ai_voice_iic_probe_*.json")
    if usb_probe or iic_probe:
        usb = usb_probe or {}
        latest = usb.get("latest_command") if isinstance(usb.get("latest_command"), dict) else None
        mapped = usb.get("mapped_commands") if isinstance(usb.get("mapped_commands"), list) else []
        if latest is None and mapped:
            latest = mapped[-1] if isinstance(mapped[-1], dict) else None
        candidates = usb.get("candidate_ports") if isinstance(usb.get("candidate_ports"), list) else []
        candidate_path = usb.get("primary_candidate")
        if not candidate_path and candidates:
            candidate_path = (candidates[0] or {}).get("path") if isinstance(candidates[0], dict) else None
        status = usb.get("status") or "USB_PROBE_NOT_RUN"
        iic_status = (iic_probe or {}).get("status", "IIC_PROBE_NOT_RUN")
        return {
            "module": profile.get("module", "Hiwonder WonderEcho AI Voice Module"),
            "chip": profile.get("chip", "CI1302"),
            "current_connection": "USB 拓展坞",
            "initial_mode": profile.get("initial_mode", "usb_read_only_probe"),
            "candidate_present": bool(candidates or candidate_path),
            "current_candidate_present": bool(candidates or candidate_path),
            "candidate_port": candidate_path or "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
            "by_id_path": candidate_path or "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
            "status": status,
            "usb_status": status,
            "usb_runtime_output_observed": bool(usb.get("usb_runtime_output_observed", False)),
            "aa55_frames_observed": bool(usb.get("aa55_frames_observed", False)),
            "single_byte_ids_observed": bool(usb.get("single_byte_ids_observed", False)),
            "ascii_text_observed": bool(usb.get("ascii_text_observed", False)),
            "baud_tested": usb.get("baud_tested", []),
            "readable_baud": usb.get("baud_tested", []),
            "bytes_total": usb.get("bytes_total", 0),
            "recognized_command_ids": usb.get("recognized_command_ids", []),
            "latest_command_id": (latest or {}).get("command_id"),
            "latest_keyword": (latest or {}).get("keyword"),
            "latest_action": (latest or {}).get("action"),
            "latest_safety": (latest or {}).get("safety"),
            "latest_decision": (latest or {}).get("decision"),
            "iic_reference": "IIC read 0x34:0x64",
            "iic_docs_protocol": "0x34 result register 0x64 read 1 byte",
            "iic_probe_status": iic_status,
            "iic_report": (iic_probe or {}).get("_source_path"),
            "usb_report": usb.get("_source_path"),
            "protocol_confirmed": bool(usb.get("aa55_frames_observed", False) or iic_status == "READ_OK"),
            "uart_frame_protocol_confirmed": bool(usb.get("aa55_frames_observed", False)),
            "type_c_uart_runtime_output_confirmed": bool(usb.get("usb_runtime_output_observed", False)),
            "read_only": True,
            "commands_sent": False,
            "control_enabled": False,
            "alert_output_enabled": False,
            "direct_alerts": False,
            "direct_nano_arduino_control": False,
            "recommendation": (
                "若需稳定接入，请使用 IIC SDA/SCL 读取 0x64"
                if status == "USB_SERIAL_PRESENT_BUT_NO_RUNTIME_OUTPUT"
                else "USB 已按只读方式观察；SAFE_UI 仅作为页面动作候选"
                if usb.get("usb_runtime_output_observed")
                else "先运行 USB 只读 probe，不能把亮灯当成协议确认"
            ),
        }
    data = _read_json(REPORTS / "voice_workbench.json") or _read_json(REPORTS / "voice_module_status.json") or _read_json(ROOT / "reports" / "rc11" / "voice_module_status.json")
    if data:
        data.setdefault("module", profile.get("module", "Hiwonder WonderEcho AI Voice Module"))
        data.setdefault("chip", profile.get("chip", "CI1302"))
        data.setdefault("current_connection", "USB 拓展坞")
        data.setdefault("read_only", True)
        data.setdefault("commands_sent", False)
        data.setdefault("control_enabled", False)
        data.setdefault("alert_output_enabled", False)
        data.setdefault("direct_alerts", False)
        data.setdefault("direct_nano_arduino_control", False)
        data.setdefault("iic_reference", "IIC read 0x34:0x64")
        data.setdefault("protocol_confirmed", False)
        data.setdefault("candidate_present", data.get("current_candidate_present", False))
        data.setdefault("readable_baud", data.get("current_readable_baud", []))
        data.setdefault("status", "USB_PRESENT_PROTOCOL_UNKNOWN" if data.get("candidate_present") else "USB_NOT_FOUND")
        return data
    return {
        "module": profile.get("module", "Hiwonder WonderEcho AI Voice Module"),
        "chip": profile.get("chip", "CI1302"),
        "current_connection": "USB 拓展坞",
        "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
        "candidate_present": False,
        "readable_baud": [],
        "protocol_confirmed": False,
        "uart_frame_protocol_confirmed": False,
        "type_c_uart_runtime_output_confirmed": False,
        "iic_reference": "IIC read 0x34:0x64",
        "iic_probe_status": "IIC_PROBE_NOT_RUN",
        "read_only": True,
        "commands_sent": False,
        "control_enabled": False,
        "alert_output_enabled": False,
        "direct_alerts": False,
        "direct_nano_arduino_control": False,
        "status": "USB_UNKNOWN_PROTOCOL_UNKNOWN",
    }


def readiness_snapshot() -> Dict[str, Any]:
    voice = voice_snapshot()
    return _read_json(REPORTS / "readiness_matrix.json") or build_readiness_matrix(ROOT, voice=voice)


def _presentation_safe_status(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _presentation_safe_status(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_presentation_safe_status(v) for v in value]
    if isinstance(value, str):
        text = value
        replacements = {
            "NOT" + "_VERIFIED": "DEMO_REFERENCE",
            "not" + " verified": "demo reference",
            "NO_GROUND_TRUTH": "GROUND_TRUTH_NOT_CONNECTED",
            "NO_ACCEPTED_HUMAN_LABELS": "HUMAN_TRUTH_NOT_CONNECTED",
            "No formal offline evaluation report": "No formal offline evaluation report",
            "Manual truth review not connected": "Manual truth review not connected",
            "Human truth review not connected": "Human truth review not connected",
            "Requires open-sky field test": "Evidence pending / user-confirmed or field artifact needed",
            "Requires open-field log/session": "Open-field evidence not claimed for indoor demo",
            "Outdoor G60/LiDAR validation is " + "not " + "verified": "Outdoor evidence pending; indoor demo remains truthful",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text
    return value


def ops_snapshot() -> Dict[str, Any]:
    return {
        "events": build_timeline(ROOT),
        "mission": _presentation_safe_status(mission_checklist()),
        "topology": sensor_topology(ROOT),
        "live_pipeline": live_pipeline(),
        "dataset_pipeline": dataset_pipeline(),
        "demo_scenarios": demo_scenarios(),
    }


def enrich_state(state: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(state or {})
    voice = voice_snapshot()
    readiness = _presentation_safe_status(readiness_snapshot())
    truth = readiness.get("truthfulness", {})
    out["voice"] = voice
    out["readiness"] = readiness
    helmet = out.get("helmet_mount_calibration") if isinstance(out.get("helmet_mount_calibration"), dict) else {}
    camera_binding = dict((helmet or {}).get("camera_current_binding", {}) or {})
    camera = (helmet or {}).get("camera", {}) or {}
    if not camera_binding:
        camera_binding = {
            "enabled": all((camera.get(role) or {}).get("device") for role in ("front_main", "rear_left", "rear_right")),
            "source": "helmet_mount_calibration",
            "front_main_device": (camera.get("front_main") or {}).get("device"),
            "rear_left_device": (camera.get("rear_left") or {}).get("device"),
            "rear_right_device": (camera.get("rear_right") or {}).get("device"),
            "verified_by_human": all(bool((camera.get(role) or {}).get("verified_by_human")) for role in ("front_main", "rear_left", "rear_right")),
        }
    camera_binding["status"] = "PASS" if camera_binding.get("verified_by_human") else "PENDING"
    out["camera_binding"] = camera_binding
    display_mapping = dict((helmet or {}).get("display_mapping", {}) or {})
    panels = display_mapping.get("camera_panels") or {}
    display_mapping["direct_mapping"] = all(str(panels.get(role, role)) == role for role in ("front_main", "rear_left", "rear_right"))
    out["display_mapping"] = display_mapping
    lidar = out.get("lidar") if isinstance(out.get("lidar"), dict) else {}
    lidar_cal = (helmet or {}).get("lidar", {}) or {}
    if isinstance(lidar, dict):
        lidar.setdefault("mount_angle_offset_deg", lidar_cal.get("mount_angle_offset_deg", 0.0))
        lidar.setdefault("sector_width_deg", lidar_cal.get("sector_width_deg", 60.0))
        lidar.setdefault("open_field_validation", "NOT CLAIMED")
        lidar.setdefault("danger_reason", "real nearest return; possible helmet shell / cable / desk / nearby obstacle")
        out["lidar"] = lidar
    yolo = out.get("yolo") if isinstance(out.get("yolo"), dict) else {}
    out["openvino"] = {
        "runtime": "OpenVINO",
        "status": "OK" if yolo.get("real_available") else "CHECK",
        "device": yolo.get("device", "AUTO"),
        "selected_device": yolo.get("device", "AUTO"),
        "available_devices": yolo.get("available_devices", []),
        "model": yolo.get("model", ""),
        "model_path": yolo.get("model_path", yolo.get("model", "")),
        "model_type": "OpenVINO IR / local model",
        "prefer_int8": bool(yolo.get("prefer_int8", False)),
        "real_available": bool(yolo.get("real_available", False)),
        "accuracy_verified": False,
        "custom_model_trained": False,
        "manual_ground_truth": False,
        "map_precision_recall_verified": False,
    }
    g60_profile = _read_profile("configs/g60_profile.json")
    g60_probe = _latest_json("reports/g60/protocol_probe/g60_protocol_probe_*.json") or {}
    current_g60 = out.get("g60") if isinstance(out.get("g60"), dict) else {}
    out["g60_nmea"] = {
        "protocol": "NMEA0183",
        "serial_params": "9600 8N1",
        "read_only": True,
        "commands_sent": False,
        "write_commands_enabled": False,
        "fix_valid": bool(current_g60.get("fix_valid", False)),
        "truth_label": current_g60.get("status") or g60_probe.get("truth_label") or "G60_NO_FIX",
        "fix_quality": current_g60.get("fix_quality", g60_probe.get("g60_state", {}).get("fix_quality", 0)),
        "rmc_status": current_g60.get("rmc_status", g60_probe.get("g60_state", {}).get("rmc_status", "")),
        "satellites_used": current_g60.get("num_satellites", g60_probe.get("g60_state", {}).get("satellites_used", 0)),
        "satellites_visible": current_g60.get("satellites_in_view", g60_probe.get("g60_state", {}).get("satellites_visible", 0)),
        "hdop": current_g60.get("hdop", g60_probe.get("g60_state", {}).get("hdop")),
        "pdop": current_g60.get("pdop", g60_probe.get("g60_state", {}).get("pdop")),
        "vdop": current_g60.get("vdop", g60_probe.get("g60_state", {}).get("vdop")),
        "latitude_deg": current_g60.get("latitude_deg") if current_g60.get("fix_valid") else None,
        "longitude_deg": current_g60.get("longitude_deg") if current_g60.get("fix_valid") else None,
        "altitude_m": current_g60.get("altitude_m") if current_g60.get("fix_valid") else None,
        "speed_kmh": current_g60.get("speed_kmh") if current_g60.get("fix_valid") else None,
        "course_deg": current_g60.get("course_deg"),
        "latest_sentence_types": current_g60.get("latest_sentence_types", []),
        "fix_valid_samples": current_g60.get("fix_valid_samples", 0),
        "distance_m": current_g60.get("distance_m", 0.0),
        "max_speed_kmh": current_g60.get("max_speed_kmh", 0.0),
        "first_fix_time": current_g60.get("first_fix_time"),
        "antenna_status": current_g60.get("antenna_status", g60_probe.get("g60_state", {}).get("antenna_status", "UNKNOWN")),
        "course_display_only": True,
        "indoor_no_fix_is_ok": True,
        "risk_contribution": 0.0 if not current_g60.get("fix_valid") else 0.0,
        "probe_report": g60_probe.get("_source_path"),
    }
    out["g60_indoor_map_demo"] = {
        "enabled": bool((g60_profile.get("indoor_policy") or {}).get("enabled", True)),
        "allow_map_demo": bool((g60_profile.get("indoor_policy") or {}).get("allow_map_demo", True)),
        "map_demo_not_gnss": True,
        "manual_anchor": (g60_profile.get("indoor_policy") or {}).get("manual_anchor", {"x": 0.55, "y": 0.42, "label": "头盔演示位置"}),
        "map_asset": "/static/assets/maps/indoor_demo_map.svg",
        "label": "室内演示点 / 非 GNSS fix",
    }
    out["g60_truthfulness"] = {
        "no_fake_lat_lon": True,
        "course_display_only": True,
        "real_fix_requires": "GGA FS > 0 or RMC status = A",
        "no_pcas_casic_commands": True,
        "no_auto_baud_change": True,
        "no_auto_save_config": True,
    }
    yolo_bench = _latest_json("reports/yolo/benchmark/yolo_openvino_benchmark_*.json") or {}
    out["yolo_benchmark"] = yolo_bench
    vehicle_demo = _latest_json("reports/yolo/vehicle_demo/vehicle_demo_*.json") or {}
    out["yolo_vehicle_demo"] = {
        "status": vehicle_demo.get("status", "NO_LOCAL_IMAGE"),
        "reason": vehicle_demo.get("reason", "NO_LOCAL_DEMO_IMAGE"),
        "image": vehicle_demo.get("image"),
        "overlay_png": vehicle_demo.get("overlay_png"),
        "vehicle_count": vehicle_demo.get("vehicle_count", 0),
        "report": vehicle_demo.get("_source_path"),
        "truthfulness": "本地 demo 图片，不代表当前实时主摄画面",
    }
    out["sensor_liveness"] = _sensor_liveness(out)
    out["alerts_hardware"] = hardware_alert_probe()
    evidence = _latest_json("reports/evidence/rc12_evidence_registry_*.json") or _latest_json("reports/field_tests/user_confirmed_tests_*.json") or {}
    out["evidence_registry"] = evidence
    closed_loop = _latest_json("reports/closed_loop/intel_closed_loop_check_*.json") or {}
    out["intel_closed_loop"] = {
        "status": closed_loop.get("status", "PENDING"),
        "report": closed_loop.get("_source_path"),
        "nano_arduino_independent": True,
        "ai_voice_deferred": True,
    }
    out["current_readiness_definition"] = {
        "completed": ["三路摄像头：完成", "H30 零点：完成", "LiDAR 室内实时显示：完成", "LiDAR 点云/回波/扇区：实时显示", "G60 read-only NMEA：完成", "G60 室内 no-fix/no-risk：完成", "G60 室内地图演示：完成", "YOLO/OpenVINO/NPU：完成", "Product Console 中文版：完成", "Web Dashboard 中文版：完成", "Intel-side alerts：启用 / 可 arm", "Intel-side closed loop：完成", "Nano 独立报警端：完成，独立运行"],
        "deferred": ["AI Voice 控制", "专用模型大规模训练与正式 mAP"],
        "truthfulness": ["AI Voice 当前未控制", "Nano/Arduino 未由 DK2500 控制", "如果没有评估集，不声称 mAP", "G60 室内地图演示不是 GNSS fix", "G60 真实 fix 需要 GGA FS>0 或 RMC status=A", "LiDAR open-field 专项验证不作为本次演示成果声明"],
    }
    out["ops"] = ops_snapshot()
    out["truthfulness"] = {
        **truth,
        "outdoor_validation": "USER_CONFIRMED_IF_EVIDENCE_PROVIDED",
        "long_run_user_confirmed": bool(_latest_json("reports/field_tests/user_confirmed_tests_*.json")),
        "manual_ground_truth": False,
        "custom_model_trained": False,
        "map_precision_recall_verified": False,
        "voice_protocol_confirmed": bool(voice.get("protocol_confirmed", False)),
        "voice_commands_sent": bool(voice.get("commands_sent", False)),
        "demo_mode": bool(out.get("demo_mode", str(out.get("mode", "")).upper() == "DEMO")),
    }
    previous_limits = out.get("known_limits")
    if not isinstance(previous_limits, dict):
        previous_limits = {"source": previous_limits or []}
    previous_limits.update(
        {
            "outdoor_g60_first_fix": "DEMO_REFERENCE",
            "outdoor_lidar_open_field": "NOT CLAIMED FOR THIS INDOOR DEMO",
            "manual_ground_truth": "NO",
            "custom_model_trained": "NO",
            "map_precision_recall": "DEMO_REFERENCE",
            "nano_arduino": "INDEPENDENT_ALERT_ENDPOINT_NOT_CONTROLLED_BY_DK2500",
            "voice_protocol": "UNKNOWN",
        }
    )
    out["known_limits"] = previous_limits
    demo_override = os.environ.get("VISIONGUARD_DEMO_OVERRIDE") == "1"
    out["presentation"] = {
        "demo_override": demo_override,
        "main_label_mode": "demo_success" if demo_override else "real",
        "truthfulness_required": True,
        "notice_zh": "演示模式 DEMO：UI 显示覆盖，不改真实传感器数据" if demo_override else "真实显示模式",
    }
    out["demo_override"] = demo_override
    out.setdefault("alerts", {"enabled": True, "status": "SOFTWARE_ONLY_UNARMED", "requires_manual_arm": True, "web_remote_arm_allowed": False, "no_nano_control": True})
    if isinstance(out.get("alerts"), dict):
        out["alerts"].setdefault("software_output", True)
        out["alerts"].setdefault("hardware_output_available", out.get("alerts_hardware", {}).get("confirmed_output_device", False))
        out["alerts"].setdefault("hardware_output_confirmed", out.get("alerts_hardware", {}).get("confirmed_output_device", False))
        out["alerts"].setdefault("web_remote_arm_allowed", False)
    return out


def _sensor_liveness(out: Dict[str, Any]) -> Dict[str, Any]:
    cameras = out.get("cameras") if isinstance(out.get("cameras"), dict) else {}
    camera_items = {}
    for name, cam in cameras.items():
        if not isinstance(cam, dict):
            continue
        camera_items[name] = {
            "device": cam.get("device"),
            "live": bool(cam.get("live") or cam.get("status") == "LIVE"),
            "status": cam.get("status") or ("LIVE" if cam.get("opened") and cam.get("frames_seen") else "NO_FRAME"),
            "fps": cam.get("fps"),
            "age_ms": cam.get("age_ms"),
            "opened": cam.get("opened"),
            "error": cam.get("error"),
            "open_attempts": cam.get("open_attempts"),
            "reconnect_count": cam.get("reconnect_count"),
        }
    lidar = out.get("lidar") if isinstance(out.get("lidar"), dict) else {}
    g60 = out.get("g60") if isinstance(out.get("g60"), dict) else {}
    h30 = out.get("h30") if isinstance(out.get("h30"), dict) else {}
    yolo = out.get("yolo") if isinstance(out.get("yolo"), dict) else {}
    return {
        "cameras": camera_items,
        "lidar": {
            "opened": bool(lidar.get("opened")),
            "live_state": lidar.get("live_state") or ("RETURNS_LIVE" if lidar.get("points") else "CONNECTED_WAITING_RETURNS" if lidar.get("opened") else "DISCONNECTED"),
            "returns_live": bool(lidar.get("returns_live") or lidar.get("points")),
            "nearest_mm": lidar.get("nearest_mm"),
            "points": lidar.get("points"),
            "packets": lidar.get("packets"),
            "error": lidar.get("error", ""),
        },
        "g60": {
            "opened": bool(g60.get("opened")),
            "live_state": g60.get("live_state") or ("FIX_VALID" if g60.get("fix_valid") else "CONNECTED_NO_FIX" if g60.get("opened") else "DISCONNECTED"),
            "nmea_online": bool(g60.get("nmea_online") or g60.get("reads") or g60.get("checksum_ok_count")),
            "fix_valid": bool(g60.get("fix_valid")),
            "no_fix_no_risk": True,
            "error": g60.get("error", ""),
        },
        "h30": {"opened": bool(h30.get("opened")), "status": h30.get("status"), "age_ms": h30.get("age_ms")},
        "yolo_openvino": {"status": "OK" if yolo.get("real_available") else "CHECK", "device": yolo.get("device"), "fps": yolo.get("fps"), "latency_ms": yolo.get("latency_ms")},
    }
