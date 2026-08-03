# RC7.2 Visual Polish and Upper-Computer Style Upgrade

RC7.2 is a visual and operator-experience polish layer for the RC7 Multi-View Console. It does not modify RC6 fusion rules, sensor drivers, LiDAR thresholds, YOLO/NPU/model loading, TTC, or alert logic.

## What Changed

- Unified dark and high-contrast palettes for an upper-computer style dashboard.
- Larger risk, distance, attitude, GNSS, recording, and health metrics.
- Cleaner header with BASE RISK, FINAL RISK, mode, elapsed time, and REC state.
- Shorter footer navigation so safety flags live in page content instead of one long help string.
- Professional replay placeholders for camera pages when CSV replay has no video frames.
- LiDAR page renders a sector radar summary when replay CSV has distances but no point cloud.
- H30 page uses a larger attitude horizon, compass ring, quality panel, pose risk panel, and replay-safe history curves.
- G60 page uses a GNSS no-fix panel, satellite quality bars, and an offline local track grid.
- Fusion page renders a visual node flow rather than a text dump.
- Recording and Health pages shorten long paths to avoid non-ASCII path rendering problems.

## Safety Boundaries

- G60 no-fix does not participate in risk.
- H30 yaw is display only.
- G60 course is display only.
- Alerts default to off.
- RC7.2 UI screenshots are for operator visualization, not mAP, precision, recall, or safety certification.
- Current custom model trained = NO.
- Manual ground truth = NO.

## Screenshot Review

Use replay screenshot export for quick visual review without opening hardware:

```bash
.venv/bin/python scripts/visionguard_rc7_multiview_console.py \
  --mode replay \
  --replay-csv recordings/rc7/<session>.csv \
  --headless \
  --page overview \
  --seconds 3 \
  --save-screenshots-dir reports/rc7_ui/screenshots_rc7_2 \
  --screenshot-every-sec 1
```

Replay screenshot export reads CSV only and does not open cameras, LiDAR, H30, or G60.
