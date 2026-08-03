# RC8 Live Performance + YOLO + Presentation UI

RC8 is a new live runtime and presentation console layer for VisionGuard. It keeps the RC6/RC7 safety rules intact while improving live responsiveness, adding an explicit YOLO REAL demo preset, and rendering a larger presentation-oriented UI.

## Scope

- RC8 does not replace RC6/RC7 fusion algorithms.
- RC8 does not modify LiDAR, H30, G60, camera, YOLO, TTC, or alert drivers.
- RC8 uses worker threads to keep cameras, LiDAR, H30, G60, YOLO, UI, and recording from blocking each other.
- RC8 default YOLO mode is `off`; `run_rc8_live_yolo_demo.sh` explicitly attempts YOLO REAL.
- RC8 does not download models and does not train models.

## YOLO

YOLO REAL depends on local model files and the local OpenVINO runtime. The demo uses AUTO device selection and prefers the existing INT8 model if present. If YOLO fails to load, RC8 shows `YOLO ERROR/UNAVAILABLE` and keeps the main UI running.

Current model status remains honest:

- Custom model trained = NO
- Manual ground truth = NO
- mAP / precision / recall verified = NO

## Safety Boundaries

- G60 indoor no-fix is normal.
- G60 no-fix does not participate in risk.
- H30 yaw is display-only.
- G60 course is display-only.
- H30/G60 alerts are OFF by default.
- RC8 performance benchmark measures engineering FPS/latency, not model accuracy.

## Useful Commands

Replay presentation without opening hardware:

```bash
bash scripts/run_rc8_presentation_replay.sh
```

Live YOLO demo when a display is available:

```bash
bash scripts/run_rc8_live_yolo_demo.sh
```

Headless performance benchmark:

```bash
bash scripts/run_rc8_performance_benchmark.sh
```

If live UI latency is high, reduce `--yolo-target-fps`, increase `--yolo-every-n`, or run YOLO only on `front`.
