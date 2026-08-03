# VisionGuard RC7 Multi-View Operator Console

RC7 is a multi-page operator-console front end. It does not replace the RC6 algorithm, and it does not modify fusion rules, sensor drivers, LiDAR thresholds, YOLO/NPU/model loading, TTC, or alert logic.

## Pages

- Overview: final risk, base risk, risk sources, and sensor status cards.
- Cameras: three camera status and YOLO display state.
- LiDAR: 360 degree radar-style point view, sector distances, packets, points, and indoor close-return note.
- H30: pitch/roll/yaw display, attitude horizon, compass ring, quality, and pose risk status.
- G60: GNSS fix state, antenna status, satellite counts, speed, course, and local offline trajectory plot.
- Fusion: base risk + H30 pitch/roll pose + G60 speed context = final risk.
- Recording: live/replay mode, record path, samples, event markers, latest CSV.
- Health: device paths and indoor engineering rules.

## Keyboard

- `1` Overview
- `2` Cameras
- `3` LiDAR
- `4` H30
- `5` G60
- `6` Fusion
- `7` Recording/Replay
- `8` Health
- `Tab` next page
- `b` previous page
- `d` debug overlay toggle
- `r` event marker, log/CSV marker only
- `p` pause/continue replay
- `q` exit

## Live vs Replay

Live mode opens only explicitly enabled hardware. H30 and G60 are not opened unless their `--enable-*` flags are provided.

Replay mode reads CSV files only. It does not open cameras, LiDAR, H30, or G60. Replay is useful for UI review and reporting, not a real performance evaluation.

If there is no `DISPLAY` or `WAYLAND_DISPLAY`, RC7 automatically falls back to headless mode.

## Screenshot Export

RC7 can export PNG screenshots from either live mode or replay mode:

```bash
.venv/bin/python scripts/visionguard_rc7_multiview_console.py \
  --mode replay \
  --replay-csv recordings/rc7/<session>.csv \
  --headless \
  --page overview \
  --seconds 3 \
  --save-screenshots-dir reports/rc7_ui/screenshots \
  --screenshot-every-sec 1
```

Screenshot export renders the OpenCV canvas even in headless mode. It does not require `cv2.imshow`, `DISPLAY`, or `WAYLAND_DISPLAY`. Replay screenshot export reads only the CSV file and does not open cameras, LiDAR, H30, or G60. Each saved PNG prints `RC7_SCREENSHOT_SAVED path=...`, and program exit prints `RC7_SCREENSHOT_SUMMARY saved=<N> dir=<dir>`.

## Safety Boundaries

- G60 indoor no-fix is normal.
- G60 no-fix does not participate in risk.
- H30 yaw is display only.
- G60 course is display only.
- Alerts default to off.
- LiDAR laboratory DANGER can come from close environment returns such as bench, cable, mount, or wall.
- Current custom model trained = NO.
- Manual ground truth = NO.
- mAP / precision / recall are not verified.
- RC7 UI must not be treated as a real safety certification or performance evaluation.

## RC7.2 Visual Polish

RC7.2 upgrades the OpenCV UI theme, widgets, page layout, replay placeholders, LiDAR radar summary, H30 attitude display, G60 GNSS panel, fusion flow diagram, and path-safe recording/health displays. It is UI-only and does not change fusion logic, sensor drivers, alerts, LiDAR thresholds, YOLO/NPU/model loading, or TTC.

## RC7.3 Visual QA Fix

RC7.3 is a UI-only QA pass. It fixes header overlap, simplifies the footer, increases text hierarchy, clips the H30 horizon inside its card, improves replay camera placeholders, makes G60 no-fix look like a normal GNSS waiting state, clarifies the fusion flow, and shortens displayed paths. It does not change fusion algorithms, sensor drivers, alerts, LiDAR thresholds, YOLO/NPU/model loading, TTC, or camera mapping.

## Clean Contact Sheet Export

Use `scripts/make_rc7_contact_sheet.py` to build a clean 2 x 4 demo contact sheet from page screenshots. By default it does not overlay large page labels on tiles, and it also copies representative page images into `reports/rc7_ui/demo_pages/` as `overview.png`, `cameras.png`, `lidar.png`, `h30.png`, `g60.png`, `fusion.png`, `recording.png`, and `health.png`. This is a presentation/export helper only; it does not open hardware or change fusion logic.
