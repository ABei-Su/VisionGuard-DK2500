#!/usr/bin/env python3
"""VisionGuard RC6 experimental console with optional H30 and G60 context.

H30 and G60 are disabled by default. This script does not modify the stable
RC1/RC2/RC5/HUD paths and does not send configuration commands to either
device.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import logging
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config, setup_logging
from visionguard.fusion.g60_context import G60ContextResult, evaluate_g60_context
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator, H30PoseRiskResult
from visionguard.fusion.rc6_multisensor_fusion import RC6FusionResult, fuse_rc6
from visionguard.gnss.g60_adapter import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Adapter, G60State
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30Pose, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarSectorSummary

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None


BASE_HUD_PATH = ROOT / "scripts" / "visionguard_hud_threecam_lidar.py"
LOGGER = logging.getLogger("visionguard_final_console_rc6_h30_g60_fusion")

FOURCC = "MJPG"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
WINDOW_NAME = "VisionGuard RC6 - H30/G60 Fusion Console"


@dataclass
class H30Runtime:
    enabled: bool = False
    display_only: bool = True
    fusion_enabled: bool = False
    alert_enabled: bool = False
    record_enabled: bool = False
    shadow_risk_enabled: bool = False
    port: str = DEFAULT_H30_YIS_PORT
    baud: int = DEFAULT_H30_YIS_BAUD
    adapter: H30PoseAdapter | None = None
    pose: H30Pose | None = None
    risk: H30PoseRiskResult | None = None
    evaluator: H30PoseRiskEvaluator | None = None
    status: str = "OFF"
    serial_opened: bool = False
    frames_seen: int = 0
    valid_frames: int = 0
    invalid_frames: int = 0
    last_update_s: float = 0.0
    last_warning_s: float = 0.0
    error: str = ""

    @property
    def valid_rate(self) -> float:
        return self.valid_frames / self.frames_seen if self.frames_seen else 0.0


@dataclass
class G60Runtime:
    enabled: bool = False
    display_only: bool = True
    fusion_enabled: bool = False
    alert_enabled: bool = False
    record_enabled: bool = False
    shadow_context_enabled: bool = False
    port: str = DEFAULT_G60_PORT
    baud: int = DEFAULT_G60_BAUD
    stale_seconds: float = 3.0
    min_satellites: int = 4
    max_hdop: float = 4.0
    adapter: G60Adapter | None = None
    state: G60State | None = None
    context: G60ContextResult | None = None
    status: str = "OFF"
    serial_opened: bool = False
    samples_seen: int = 0
    last_update_s: float = 0.0
    last_warning_s: float = 0.0
    error: str = ""


@dataclass
class RC6Recorder:
    enabled: bool = False
    path: Path | None = None
    file: Any = None
    writer: csv.DictWriter | None = None
    samples_written: int = 0


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC6 H30 + G60 multisensor experimental console.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0")
    parser.add_argument("--lidar-baud", "--baud", dest="lidar_baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--display-scale", type=float, default=0.75)
    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)
    parser.add_argument("--yolo-mode", choices=("off", "mock", "real", "auto"), default="auto")
    parser.add_argument("--yolo-device", choices=("CPU", "GPU", "NPU", "AUTO"), default="CPU")
    parser.add_argument("--prefer-int8", action="store_true")
    parser.add_argument("--yolo-cameras", default="front")
    parser.add_argument("--class-profile", default="riding")

    parser.add_argument("--enable-h30-ui", action="store_true")
    parser.add_argument("--enable-h30-record", action="store_true")
    parser.add_argument("--enable-h30-shadow-risk", action="store_true")
    parser.add_argument("--enable-h30-fusion", action="store_true")
    parser.add_argument("--enable-h30-alerts", action="store_true")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--h30-display-only", action="store_true", default=True)
    parser.add_argument("--h30-warn-deg", type=float, default=25.0)
    parser.add_argument("--h30-danger-deg", type=float, default=45.0)
    parser.add_argument("--h30-debounce-seconds", type=float, default=0.5)

    parser.add_argument("--enable-g60-ui", action="store_true")
    parser.add_argument("--enable-g60-record", action="store_true")
    parser.add_argument("--enable-g60-shadow-context", action="store_true")
    parser.add_argument("--enable-g60-fusion", action="store_true")
    parser.add_argument("--enable-g60-alerts", action="store_true")
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--g60-display-only", action="store_true", default=True)
    parser.add_argument("--g60-stale-seconds", type=float, default=3.0)
    parser.add_argument("--g60-min-satellites", type=int, default=4)
    parser.add_argument("--g60-max-hdop", type=float, default=4.0)

    parser.add_argument("--record-dir", default="recordings/rc6")
    parser.add_argument("--session-name", default="")
    parser.add_argument("--record-jsonl", action="store_true")
    parser.add_argument("--record-csv", action="store_true", default=True)
    args = parser.parse_args()

    _setup_logging()
    base_hud = _load_base_hud()

    show_window = bool(not args.headless and cv2 is not None)
    if show_window and not base_hud._has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode.")
        show_window = False

    h30 = _initialize_h30(args)
    g60 = _initialize_g60(args)
    recorder = _open_recorder(args, h30, g60)

    LOGGER.info(
        "H30_ENABLED=%s H30_SERIAL_OPENED=%s G60_ENABLED=%s G60_SERIAL_OPENED=%s "
        "H30_FUSION_ENABLED=%s G60_FUSION_ENABLED=%s H30_ALERT_ENABLED=%s G60_ALERT_ENABLED=%s",
        h30.enabled,
        h30.serial_opened,
        g60.enabled,
        g60.serial_opened,
        h30.fusion_enabled,
        g60.fusion_enabled,
        h30.alert_enabled,
        g60.alert_enabled,
    )
    if h30.shadow_risk_enabled:
        LOGGER.info("H30_SHADOW_RISK=True H30_FUSION_ENABLED=%s", h30.fusion_enabled)
    if g60.shadow_context_enabled:
        LOGGER.info("G60_SHADOW_CONTEXT=True G60_FUSION_ENABLED=%s", g60.fusion_enabled)
    if g60.fusion_enabled:
        LOGGER.info("G60_FUSION_ENABLED=True G60_NO_FIX_NO_RISK=True G60_COURSE_DISPLAY_ONLY=True")

    cameras = [
        base_hud.CameraRuntime("front_main", "FRONT_MAIN", args.front),
        base_hud.CameraRuntime("rear_left", "REAR_LEFT", args.left),
        base_hud.CameraRuntime("rear_right", "REAR_RIGHT", args.right),
    ]
    lidar_runtime = base_hud.LidarRuntime(
        lidar=TMiniPlusLidar(
            port=args.lidar_port,
            baud=args.lidar_baud,
            mode="real",
            timeout=0.02,
            scenario="clear_room",
            angle_offset_deg=args.angle_offset_deg,
            max_distance_m=12.0,
            smoothing_alpha=None,
            history_size=1,
        )
    )
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)

    LOGGER.info(
        "VisionGuard RC6 start: front=%s left=%s right=%s lidar=%s baud=%d yolo_mode=%s yolo_device=%s h30_enabled=%s g60_enabled=%s headless=%s seconds=%s",
        args.front,
        args.left,
        args.right,
        args.lidar_port,
        args.lidar_baud,
        args.yolo_mode,
        args.yolo_device,
        h30.enabled,
        g60.enabled,
        not show_window,
        "until_exit" if args.seconds <= 0 else f"{args.seconds:.1f}",
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0
    last_summary = base_hud._empty_summary(args.angle_offset_deg)
    base_status = "UNKNOWN"
    base_note = "LiDAR WAITING"
    fusion = fuse_rc6(base_risk_status=base_status)
    main_flow_ok = True

    try:
        now_s = time.monotonic()
        for cam in cameras:
            base_hud._try_open_camera(cam, args.width, args.height, args.fps, now_s)
        base_hud._try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            elapsed_s = now_s - start_s
            if args.seconds > 0 and elapsed_s >= args.seconds:
                break

            for cam in cameras:
                base_hud._read_camera(cam, args.width, args.height, args.fps, now_s)
            _update_h30(h30, now_s)
            _update_g60(g60, now_s)
            base_hud._read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            base_hud._prune_points(point_history, now_s)

            last_summary = base_hud._summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            base_status, base_note = _base_lidar_status(last_summary, args.warn_mm, args.danger_mm)
            fusion = _rc6_fusion(base_status, h30, g60)
            if recorder.enabled:
                _record_rc6_sample(recorder, h30, g60, last_summary, lidar_runtime, args, fusion)

            if show_window:
                canvas = _render_simple_canvas(base_hud, cameras, last_summary, base_status, base_note, h30, g60, fusion, args)
                cv2.imshow(WINDOW_NAME, base_hud._scale_for_display(canvas, args.display_scale))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    LOGGER.info("OpenCV window requested exit")
                    break

            if now_s - last_report_s >= 1.0:
                dt = now_s - last_report_s
                for cam in cameras:
                    cam.fps = cam.frames_window / max(1e-6, dt)
                    cam.frames_window = 0
                packets_total = lidar_runtime.lidar.packets_received
                points_total = lidar_runtime.lidar.points_received
                lidar_runtime.packets_window = packets_total - last_packets_total
                lidar_runtime.points_window = points_total - last_points_total
                last_packets_total = packets_total
                last_points_total = points_total
                LOGGER.info(
                    "status=%s note=%s base_risk_status=%s base_risk_score=%.2f final_risk_status=%s final_risk_score=%.2f risk_sources=%s "
                    "H30_ENABLED=%s H30_SERIAL_OPENED=%s h30_status=%s h30_valid_rate=%.3f h30_pitch=%s h30_roll=%s h30_yaw=%s "
                    "h30_pose_status=%s h30_pose_score=%.2f h30_yaw_display_only=True H30_FUSION_ENABLED=%s H30_ALERT_ENABLED=%s "
                    "G60_ENABLED=%s G60_SERIAL_OPENED=%s g60_status=%s g60_fix_valid=%s g60_context_status=%s g60_context_score=%.2f "
                    "g60_context_reason=%s G60_FUSION_ENABLED=%s G60_ALERT_ENABLED=%s g60_no_fix_no_risk=True g60_course_display_only=True "
                    "latest_antenna_status=%s latest_num_satellites=%s latest_satellites_in_view=%s "
                    "nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s lidar_packets=%d lidar_points=%d main_flow_ok=%s",
                    base_status,
                    base_note,
                    fusion.base_risk_status,
                    fusion.base_risk_score,
                    _effective_final_status(base_status, fusion, h30, g60),
                    _effective_final_score(base_status, fusion, h30, g60),
                    "+".join(fusion.risk_sources),
                    h30.enabled,
                    h30.serial_opened,
                    h30.status,
                    h30.valid_rate,
                    _num(h30.pose.pitch_deg if h30.pose else None),
                    _num(h30.pose.roll_deg if h30.pose else None),
                    _num(h30.pose.yaw_deg if h30.pose else None),
                    _h30_pose_status(h30),
                    _h30_pose_score(h30),
                    h30.fusion_enabled,
                    h30.alert_enabled,
                    g60.enabled,
                    g60.serial_opened,
                    g60.status,
                    _g60_fix_valid(g60),
                    _g60_context_status(g60),
                    _g60_context_score(g60),
                    _g60_context_reason(g60),
                    g60.fusion_enabled,
                    g60.alert_enabled,
                    _g60_value(g60.state.antenna_status if g60.state else None),
                    _g60_value(g60.state.num_satellites if g60.state else None),
                    _g60_value(g60.state.satellites_in_view if g60.state else None),
                    _mm(last_summary.nearest_distance_m),
                    _mm(last_summary.front_min_m),
                    _mm(last_summary.left_min_m),
                    _mm(last_summary.right_min_m),
                    _mm(last_summary.rear_min_m),
                    lidar_runtime.packets_window,
                    lidar_runtime.points_window,
                    main_flow_ok,
                )
                last_report_s = now_s
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        main_flow_ok = False
        LOGGER.exception("RC6 main loop failed: %s", exc)
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        _close_h30(h30)
        _close_g60(g60)
        _close_recorder(recorder)
        for cam in cameras:
            base_hud._release_camera(cam)
        try:
            lidar_runtime.lidar.close()
        except Exception as exc:
            LOGGER.debug("Ignoring LiDAR close error: %s", exc)
        if show_window and cv2 is not None:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass

    LOGGER.info(
        "VisionGuard RC6 stopped: elapsed=%.1fs main_flow_ok=%s status=%s final_risk_status=%s final_risk_score=%.2f "
        "H30_ENABLED=%s H30_SERIAL_OPENED=%s H30_FUSION_ENABLED=%s H30_ALERT_ENABLED=%s "
        "G60_ENABLED=%s G60_SERIAL_OPENED=%s G60_FUSION_ENABLED=%s G60_ALERT_ENABLED=%s "
        "g60_latest_fix_valid=%s g60_latest_num_satellites=%s g60_latest_satellites_in_view=%s g60_latest_antenna_status=%s "
        "record_path=%s samples_recorded=%d lidar_packets=%d lidar_points=%d",
        elapsed_s,
        main_flow_ok,
        base_status,
        _effective_final_status(base_status, fusion, h30, g60),
        _effective_final_score(base_status, fusion, h30, g60),
        h30.enabled,
        h30.serial_opened,
        h30.fusion_enabled,
        h30.alert_enabled,
        g60.enabled,
        g60.serial_opened,
        g60.fusion_enabled,
        g60.alert_enabled,
        _g60_fix_valid(g60),
        _g60_value(g60.state.num_satellites if g60.state else None),
        _g60_value(g60.state.satellites_in_view if g60.state else None),
        _g60_value(g60.state.antenna_status if g60.state else None),
        recorder.path or "none",
        recorder.samples_written,
        lidar_runtime.lidar.packets_received,
        lidar_runtime.lidar.points_received,
    )
    return 0 if main_flow_ok else 1


def _setup_logging() -> None:
    try:
        setup_logging(load_config())
    except Exception:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)


def _load_base_hud() -> Any:
    spec = importlib.util.spec_from_file_location("visionguard_base_hud", BASE_HUD_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to import base HUD script: {BASE_HUD_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _initialize_h30(args: argparse.Namespace) -> H30Runtime:
    requested = bool(args.enable_h30_ui or args.enable_h30_record or args.enable_h30_shadow_risk or args.enable_h30_fusion or args.enable_h30_alerts)
    runtime = H30Runtime(
        enabled=requested,
        display_only=True,
        fusion_enabled=bool(args.enable_h30_fusion),
        alert_enabled=bool(args.enable_h30_alerts),
        record_enabled=bool(args.enable_h30_record),
        shadow_risk_enabled=bool(args.enable_h30_shadow_risk or args.enable_h30_fusion),
        port=str(args.h30_port),
        baud=int(args.h30_baud),
        evaluator=H30PoseRiskEvaluator(args.h30_warn_deg, args.h30_danger_deg, args.h30_debounce_seconds),
    )
    if not runtime.enabled:
        LOGGER.info("H30 disabled; serial port will not be opened")
        return runtime
    try:
        runtime.adapter = H30PoseAdapter(port=runtime.port, baud=runtime.baud, timeout=0.01)
        runtime.adapter.open()
        time.sleep(0.2)
        runtime.adapter.reset_input_buffer()
        runtime.serial_opened = True
        runtime.status = "H30_WAITING"
        LOGGER.info("H30 enabled read_only=True port=%s baud=%d display_only=True fusion_enabled=%s alert_enabled=%s", runtime.port, runtime.baud, runtime.fusion_enabled, runtime.alert_enabled)
    except Exception as exc:
        runtime.status = "H30_UNAVAILABLE"
        runtime.error = str(exc)
        runtime.adapter = None
        runtime.serial_opened = False
        LOGGER.warning("H30 unavailable; RC6 continues: %s", exc)
    return runtime


def _update_h30(runtime: H30Runtime, now_s: float) -> None:
    if not runtime.enabled:
        runtime.status = "OFF"
        return
    if runtime.adapter is None:
        runtime.status = "H30_UNAVAILABLE"
        return
    if now_s - runtime.last_update_s < 0.05:
        return
    runtime.last_update_s = now_s
    try:
        frames = runtime.adapter.reader.read_frames(1, timeout_s=0.02, chunk_size=67)
    except Exception as exc:
        runtime.status = "H30_UNAVAILABLE"
        runtime.error = str(exc)
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("H30 read failed; RC6 continues: %s", exc)
            runtime.last_warning_s = now_s
        return
    if not frames:
        runtime.status = "H30_UNAVAILABLE"
        return
    pose = pose_from_frame(frames[-1])
    runtime.pose = pose
    runtime.frames_seen += 1
    if pose.valid:
        runtime.valid_frames += 1
        runtime.status = "H30_OK"
    else:
        runtime.invalid_frames += 1
        runtime.status = "H30_INVALID"
    if runtime.evaluator is not None and runtime.shadow_risk_enabled:
        runtime.risk = runtime.evaluator.evaluate(
            pitch_deg=pose.pitch_deg,
            roll_deg=pose.roll_deg,
            yaw_deg=pose.yaw_deg,
            valid=pose.valid,
            accel_norm=pose.accel_norm,
            quat_norm=pose.quat_norm,
            timestamp_s=pose.timestamp,
            fusion_allowed=runtime.fusion_enabled,
            alert_allowed=runtime.alert_enabled,
        )


def _close_h30(runtime: H30Runtime) -> None:
    if runtime.adapter is not None:
        try:
            runtime.adapter.close()
        except Exception:
            pass
    runtime.adapter = None
    runtime.serial_opened = False


def _initialize_g60(args: argparse.Namespace) -> G60Runtime:
    requested = bool(args.enable_g60_ui or args.enable_g60_record or args.enable_g60_shadow_context or args.enable_g60_fusion or args.enable_g60_alerts)
    runtime = G60Runtime(
        enabled=requested,
        display_only=True,
        fusion_enabled=bool(args.enable_g60_fusion),
        alert_enabled=bool(args.enable_g60_alerts),
        record_enabled=bool(args.enable_g60_record),
        shadow_context_enabled=bool(args.enable_g60_shadow_context or args.enable_g60_fusion),
        port=str(args.g60_port),
        baud=int(args.g60_baud),
        stale_seconds=float(args.g60_stale_seconds),
        min_satellites=int(args.g60_min_satellites),
        max_hdop=float(args.g60_max_hdop),
    )
    if not runtime.enabled:
        LOGGER.info("G60 disabled; serial port will not be opened")
        return runtime
    try:
        runtime.adapter = G60Adapter(port=runtime.port, baud=runtime.baud, timeout=0.05, stale_seconds=runtime.stale_seconds)
        runtime.adapter.open()
        runtime.serial_opened = True
        runtime.status = "G60_WAITING"
        LOGGER.info("G60 enabled read_only=True port=%s baud=%d display_only=True fusion_enabled=%s alert_enabled=%s", runtime.port, runtime.baud, runtime.fusion_enabled, runtime.alert_enabled)
    except Exception as exc:
        runtime.status = "G60_UNAVAILABLE"
        runtime.error = str(exc)
        runtime.adapter = None
        runtime.serial_opened = False
        LOGGER.warning("G60 unavailable; RC6 continues: %s", exc)
    return runtime


def _update_g60(runtime: G60Runtime, now_s: float) -> None:
    if not runtime.enabled:
        runtime.status = "OFF"
        return
    if runtime.adapter is None:
        runtime.status = "G60_UNAVAILABLE"
        runtime.context = evaluate_g60_context(None, enable_g60_context=True, enable_g60_fusion=runtime.fusion_enabled, enable_g60_alerts=runtime.alert_enabled)
        return
    if now_s - runtime.last_update_s < 0.2:
        return
    runtime.last_update_s = now_s
    try:
        runtime.state = runtime.adapter.read_state(max_lines=16)
        runtime.serial_opened = bool(runtime.state.serial_opened)
        runtime.status = runtime.state.status_text
        runtime.samples_seen += 1
    except Exception as exc:
        runtime.status = "G60_UNAVAILABLE"
        runtime.error = str(exc)
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("G60 read failed; RC6 continues: %s", exc)
            runtime.last_warning_s = now_s
    runtime.context = evaluate_g60_context(
        runtime.state,
        enable_g60_context=runtime.enabled,
        enable_g60_fusion=runtime.fusion_enabled,
        enable_g60_alerts=runtime.alert_enabled,
        min_satellites=runtime.min_satellites,
        max_hdop=runtime.max_hdop,
    )


def _close_g60(runtime: G60Runtime) -> None:
    if runtime.adapter is not None:
        try:
            runtime.adapter.close()
        except Exception:
            pass
    runtime.adapter = None
    runtime.serial_opened = False


def _open_recorder(args: argparse.Namespace, h30: H30Runtime, g60: G60Runtime) -> RC6Recorder:
    recorder = RC6Recorder(enabled=bool(h30.record_enabled or g60.record_enabled))
    if not recorder.enabled:
        return recorder
    record_dir = Path(args.record_dir)
    if not record_dir.is_absolute():
        record_dir = ROOT / record_dir
    record_dir.mkdir(parents=True, exist_ok=True)
    session = args.session_name.strip() or time.strftime("rc6_h30_g60_%Y%m%d_%H%M%S")
    recorder.path = record_dir / f"{session}.csv"
    recorder.file = recorder.path.open("w", newline="", encoding="utf-8")
    recorder.writer = csv.DictWriter(recorder.file, fieldnames=_record_fields())
    recorder.writer.writeheader()
    LOGGER.info("RC6_RECORD_ENABLED=True path=%s", recorder.path)
    return recorder


def _close_recorder(recorder: RC6Recorder) -> None:
    if recorder.file is not None:
        try:
            recorder.file.close()
        except Exception:
            pass
    recorder.file = None
    recorder.writer = None


def _record_fields() -> list[str]:
    return [
        "timestamp_ns", "timestamp_s",
        "g60_enabled", "g60_serial_opened", "g60_status", "g60_fix_valid", "g60_fix_quality", "g60_rmc_status",
        "g60_latitude_deg", "g60_longitude_deg", "g60_altitude_m", "g60_speed_mps", "g60_course_deg",
        "g60_num_satellites", "g60_satellites_in_view", "g60_hdop", "g60_pdop", "g60_vdop", "g60_antenna_status",
        "g60_context_status", "g60_context_score", "g60_context_reason", "g60_fusion_enabled", "g60_alert_enabled",
        "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_accel_norm", "h30_quat_norm",
        "h30_pose_status", "h30_pose_score", "h30_pose_reason", "h30_fusion_enabled", "h30_alert_enabled",
        "base_risk_status", "base_risk_score", "final_risk_status", "final_risk_score", "risk_sources",
        "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm",
        "lidar_packets", "lidar_points", "yolo_mode", "yolo_device", "yolo_detections_count",
    ]


def _record_rc6_sample(recorder: RC6Recorder, h30: H30Runtime, g60: G60Runtime, summary: LidarSectorSummary, lidar_runtime: Any, args: argparse.Namespace, fusion: RC6FusionResult) -> None:
    if recorder.writer is None:
        return
    now = time.time()
    pose = h30.pose
    state = g60.state
    context = g60.context
    row = {
        "timestamp_ns": int(now * 1_000_000_000),
        "timestamp_s": f"{now:.6f}",
        "g60_enabled": g60.enabled,
        "g60_serial_opened": g60.serial_opened,
        "g60_status": g60.status,
        "g60_fix_valid": _g60_fix_valid(g60),
        "g60_fix_quality": _g60_value(state.fix_quality if state else None),
        "g60_rmc_status": _g60_value(state.rmc_status if state else None),
        "g60_latitude_deg": _csv_value(state.latitude_deg if state else None),
        "g60_longitude_deg": _csv_value(state.longitude_deg if state else None),
        "g60_altitude_m": _csv_value(state.altitude_m if state else None),
        "g60_speed_mps": _csv_value(state.speed_mps if state else None),
        "g60_course_deg": _csv_value(state.course_deg if state else None),
        "g60_num_satellites": _g60_value(state.num_satellites if state else None),
        "g60_satellites_in_view": _g60_value(state.satellites_in_view if state else None),
        "g60_hdop": _csv_value(state.hdop if state else None),
        "g60_pdop": _csv_value(state.pdop if state else None),
        "g60_vdop": _csv_value(state.vdop if state else None),
        "g60_antenna_status": _g60_value(state.antenna_status if state else None),
        "g60_context_status": _g60_context_status(g60),
        "g60_context_score": f"{_g60_context_score(g60):.3f}",
        "g60_context_reason": _g60_context_reason(g60),
        "g60_fusion_enabled": g60.fusion_enabled,
        "g60_alert_enabled": g60.alert_enabled,
        "h30_valid": bool(pose.valid) if pose else False,
        "h30_pitch_deg": _csv_value(pose.pitch_deg if pose else None),
        "h30_roll_deg": _csv_value(pose.roll_deg if pose else None),
        "h30_yaw_deg": _csv_value(pose.yaw_deg if pose else None),
        "h30_accel_norm": _csv_value(pose.accel_norm if pose else None),
        "h30_quat_norm": _csv_value(pose.quat_norm if pose else None),
        "h30_pose_status": _h30_pose_status(h30),
        "h30_pose_score": f"{_h30_pose_score(h30):.3f}",
        "h30_pose_reason": _h30_pose_reason(h30),
        "h30_fusion_enabled": h30.fusion_enabled,
        "h30_alert_enabled": h30.alert_enabled,
        "base_risk_status": fusion.base_risk_status,
        "base_risk_score": f"{fusion.base_risk_score:.3f}",
        "final_risk_status": _effective_final_status(fusion.base_risk_status, fusion, h30, g60),
        "final_risk_score": f"{_effective_final_score(fusion.base_risk_status, fusion, h30, g60):.3f}",
        "risk_sources": "+".join(fusion.risk_sources),
        "lidar_nearest_mm": _mm(summary.nearest_distance_m),
        "lidar_front_mm": _mm(summary.front_min_m),
        "lidar_left_mm": _mm(summary.left_min_m),
        "lidar_right_mm": _mm(summary.right_min_m),
        "lidar_back_mm": _mm(summary.rear_min_m),
        "lidar_packets": lidar_runtime.lidar.packets_received,
        "lidar_points": lidar_runtime.lidar.points_received,
        "yolo_mode": args.yolo_mode,
        "yolo_device": args.yolo_device,
        "yolo_detections_count": 0,
    }
    try:
        recorder.writer.writerow(row)
        recorder.samples_written += 1
    except Exception as exc:
        LOGGER.warning("RC6 record write failed; continuing: %s", exc)


def _base_lidar_status(summary: LidarSectorSummary, warn_mm: float, danger_mm: float) -> tuple[str, str]:
    nearest = summary.nearest_distance_m
    if nearest is None:
        return "UNKNOWN", "LiDAR waiting"
    nearest_mm = nearest * 1000.0
    if nearest_mm <= danger_mm:
        return "DANGER", f"LiDAR close obstacle {nearest_mm:.0f} mm"
    if nearest_mm <= warn_mm:
        return "WARNING", f"LiDAR warning range {nearest_mm:.0f} mm"
    return "SAFE", f"LiDAR clear {nearest_mm:.0f} mm"


def _rc6_fusion(base_status: str, h30: H30Runtime, g60: G60Runtime) -> RC6FusionResult:
    return fuse_rc6(
        base_risk_status=base_status,
        h30_pose_result=h30.risk,
        g60_context_result=g60.context,
        enable_h30_fusion=h30.fusion_enabled,
        enable_g60_context=g60.enabled,
        enable_g60_fusion=g60.fusion_enabled,
        enable_alerts=bool(h30.alert_enabled or g60.alert_enabled),
    )


def _effective_final_status(base_status: str, fusion: RC6FusionResult, h30: H30Runtime, g60: G60Runtime) -> str:
    return fusion.final_risk_status if (h30.fusion_enabled or g60.fusion_enabled) else base_status


def _effective_final_score(base_status: str, fusion: RC6FusionResult, h30: H30Runtime, g60: G60Runtime) -> float:
    if h30.fusion_enabled or g60.fusion_enabled:
        return fusion.final_risk_score
    if base_status == "DANGER":
        return 1.0
    if base_status == "WARNING":
        return 0.5
    return 0.0


def _render_simple_canvas(base_hud: Any, cameras: list[Any], summary: LidarSectorSummary, status: str, note: str, h30: H30Runtime, g60: G60Runtime, fusion: RC6FusionResult, args: argparse.Namespace) -> Any:
    import numpy as np

    canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
    canvas[:] = (18, 22, 28)
    if cv2 is None:
        return canvas
    cv2.putText(canvas, "VisionGuard RC6 H30 + G60", (24, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (235, 240, 245), 2, cv2.LINE_AA)
    cv2.putText(canvas, f"BASE {status} | FINAL {_effective_final_status(status, fusion, h30, g60)} | {note}", (24, 86), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (210, 220, 230), 2, cv2.LINE_AA)
    cv2.putText(canvas, f"LiDAR nearest={_mm(summary.nearest_distance_m)} front={_mm(summary.front_min_m)} left={_mm(summary.left_min_m)} right={_mm(summary.right_min_m)} back={_mm(summary.rear_min_m)}", (24, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (185, 205, 220), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"H30 {h30.status} pitch={_num(h30.pose.pitch_deg if h30.pose else None)} roll={_num(h30.pose.roll_deg if h30.pose else None)} yaw={_num(h30.pose.yaw_deg if h30.pose else None)} | FUSION {'ON' if h30.fusion_enabled else 'OFF'} | ALERT {'ON' if h30.alert_enabled else 'OFF'}", (24, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (120, 220, 255), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"G60 {g60.status} fix={_g60_fix_valid(g60)} sats={_g60_value(g60.state.num_satellites if g60.state else None)} in_view={_g60_value(g60.state.satellites_in_view if g60.state else None)} antenna={_g60_value(g60.state.antenna_status if g60.state else None)} | NO_FIX_NO_RISK", (24, 224), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (120, 255, 180), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"Risk sources: {'+'.join(fusion.risk_sources)} | H30 yaw display only | G60 course display only", (24, 268), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (180, 190, 200), 1, cv2.LINE_AA)
    return canvas


def _h30_pose_status(h30: H30Runtime) -> str:
    return h30.risk.h30_pose_status if h30.risk is not None else "NOT_COMPUTED"


def _h30_pose_score(h30: H30Runtime) -> float:
    return h30.risk.h30_pose_score if h30.risk is not None else 0.0


def _h30_pose_reason(h30: H30Runtime) -> str:
    return h30.risk.h30_pose_reason if h30.risk is not None else "H30_SHADOW_RISK_OFF"


def _g60_fix_valid(g60: G60Runtime) -> bool:
    return bool(g60.state.fix_valid) if g60.state is not None else False


def _g60_context_status(g60: G60Runtime) -> str:
    return g60.context.g60_context_status if g60.context is not None else "NOT_COMPUTED"


def _g60_context_score(g60: G60Runtime) -> float:
    return g60.context.g60_context_score if g60.context is not None else 0.0


def _g60_context_reason(g60: G60Runtime) -> str:
    return g60.context.g60_context_reason if g60.context is not None else "G60_CONTEXT_OFF"


def _csv_value(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):.6f}"
    except Exception:
        return str(value)


def _num(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        return f"{float(value):.2f}"
    except Exception:
        return str(value)


def _g60_value(value: Any) -> str:
    if value is None or value == "":
        return "n/a"
    return str(value)


def _mm(value_m: float | None) -> str:
    if value_m is None:
        return ""
    return f"{value_m * 1000.0:.0f}"


if __name__ == "__main__":
    raise SystemExit(main())
