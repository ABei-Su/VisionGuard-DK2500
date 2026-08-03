#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def read_profile() -> dict[str, Any]:
    p = ROOT / "configs" / "yolo_demo_profile.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> int:
    profile = read_profile()
    ap = argparse.ArgumentParser(description="YOLO/OpenVINO/NPU runtime benchmark; no accuracy claim")
    ap.add_argument("--seconds", type=float, default=float((profile.get("benchmark") or {}).get("seconds", 20)))
    ap.add_argument("--model", default=profile.get("model_path", "models/yolov8n_openvino_model/yolov8n.xml"))
    ap.add_argument("--device", default=profile.get("preferred_device", "NPU"))
    ap.add_argument("--confidence-threshold", "--threshold", dest="confidence_threshold", type=float, default=float(profile.get("confidence_threshold", 0.25)))
    ap.add_argument("--class-filter", default=",".join(profile.get("class_filter") or []))
    ap.add_argument("--demo-replay", default="", help="Optional local replay path. Runtime benchmark still uses synthetic input unless replay decode is implemented.")
    ap.add_argument("--prefer-int8", action="store_true")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "reports" / "yolo" / "benchmark"
    out_dir.mkdir(parents=True, exist_ok=True)

    status = "WARN"
    reason = "NOT_RUN"
    latencies: list[float] = []
    available: list[str] = []
    compiled_device = args.device
    det_count = 0
    fps = 0.0

    try:
        import numpy as np
        from openvino.runtime import Core

        core = Core()
        available = list(core.available_devices)
        model_path = ROOT / args.model
        if not model_path.exists():
            reason = "MODEL_NOT_FOUND"
        else:
            model = core.read_model(str(model_path))
            compiled = core.compile_model(model, args.device)
            try:
                compiled_device = compiled.get_property("EXECUTION_DEVICES")
            except Exception:
                compiled_device = args.device
            inp = compiled.inputs[0]
            shape = list(inp.shape)
            if any((not isinstance(x, int)) or int(x) <= 0 for x in shape):
                shape = [1, 3, 640, 640]
            data = np.zeros([int(x) for x in shape], dtype=np.float32)
            infer = compiled.create_infer_request()
            start = time.monotonic()
            frames = 0
            while time.monotonic() - start < max(0.1, args.seconds):
                t0 = time.perf_counter()
                outputs = infer.infer({inp.any_name: data})
                latencies.append((time.perf_counter() - t0) * 1000.0)
                frames += 1
                det_count += _count_output_candidates(outputs, args.confidence_threshold)
            elapsed = time.monotonic() - start
            fps = frames / max(elapsed, 1e-6)
            status = "PASS"
            reason = "OPENVINO_RUNTIME_OK"
    except Exception as exc:
        reason = f"BENCHMARK_FAILED: {exc}"

    latency_avg = sum(latencies) / len(latencies) if latencies else None
    data = {
        "timestamp": ts,
        "status": status,
        "reason": reason,
        "runtime": "OpenVINO",
        "model_path": args.model,
        "device": args.device,
        "device_requested": args.device,
        "compiled_device": compiled_device,
        "available_devices": available,
        "latency_ms": latency_avg,
        "latency_ms_avg": latency_avg,
        "latency_ms_min": min(latencies) if latencies else None,
        "latency_ms_max": max(latencies) if latencies else None,
        "fps": fps,
        "det_count": det_count,
        "iterations": len(latencies),
        "confidence_threshold": args.confidence_threshold,
        "class_filter": [x.strip() for x in args.class_filter.split(",") if x.strip()],
        "demo_replay": {"available": bool(args.demo_replay), "path": args.demo_replay or None},
        "accuracy_status": "待正式评估 / not claimed",
        "map_claimed": False,
        "precision_recall_claimed": False,
        "custom_training_claimed": False,
        "synthetic_input": True,
        "note": "Synthetic input validates runtime/FPS/latency only; it is not mAP, precision, recall, or training evidence.",
    }
    j = out_dir / f"yolo_openvino_benchmark_{ts}.json"
    m = out_dir / f"yolo_openvino_benchmark_{ts}.md"
    j.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    m.write_text("\n".join([
        "# YOLO / OpenVINO / NPU Benchmark",
        "",
        f"- status: `{status}`",
        f"- reason: `{reason}`",
        f"- model_path: `{args.model}`",
        f"- device: `{args.device}`",
        f"- compiled_device: `{compiled_device}`",
        f"- available_devices: `{available}`",
        f"- latency_ms: `{latency_avg}`",
        f"- fps: `{fps:.2f}`",
        f"- det_count: `{det_count}`",
        f"- threshold: `{args.confidence_threshold}`",
        f"- class_filter: `{data['class_filter']}`",
        "- accuracy status: `待正式评估 / not claimed`",
        "- mAP / precision / recall: `NOT CLAIMED`",
    ]) + "\n", encoding="utf-8")
    print(f"yolo_benchmark_json={j}")
    print(f"yolo_benchmark_md={m}")
    print(f"YOLO_OPENVINO_BENCHMARK_{status}")
    return 0


def _count_output_candidates(outputs: Any, threshold: float) -> int:
    try:
        import numpy as np
        count = 0
        for value in outputs.values() if isinstance(outputs, dict) else []:
            arr = np.asarray(value)
            if arr.size == 0:
                continue
            count += int(np.count_nonzero(arr > threshold))
        return count
    except Exception:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
