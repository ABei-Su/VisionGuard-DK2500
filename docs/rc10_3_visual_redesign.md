# RC10.3 Visual Redesign

RC10.3 replaces the RC10.2 brown industrial look with a blue-black product style for indoor demonstration and operations review. The redesign is limited to UI, web, readiness, reporting, and read-only voice status surfaces.

## Local Product Console

Run:

```bash
bash scripts/run_rc10_3_product_console.sh
```

Generate the visual showcase:

```bash
.venv/bin/python scripts/visionguard_rc10_3_visual_showcase.py --mode live --headless --out-dir reports/rc10_3/product_pages --window-width 1920 --window-height 1080
.venv/bin/python scripts/make_rc10_3_showcase_contact_sheet.py --input-dir reports/rc10_3/product_pages --out reports/rc10_3/rc10_3_product_contact_sheet.png
```

Pages:

- overview
- cameras
- safety
- lidar
- pose
- gnss
- yolo
- health
- recording
- demo

Design changes:

- Dark navy background instead of brown.
- Cyan and electric-blue accent system.
- Larger cards and metrics.
- FINAL RISK is the visual center of overview.
- GNSS no-fix is shown as waiting for open sky, not as a false failure.
- Voice USB is shown as read-only/protocol unknown/no commands sent.

## Web Dashboard

Run:

```bash
bash scripts/run_rc10_3_web_dashboard.sh
```

Open:

```text
http://127.0.0.1:8013
```

The web dashboard keeps the standard-library `http.server` approach and static HTML/CSS/JS. It does not use npm, React, Vue, CDN assets, or a control API.

Primary APIs:

- `/api/state`
- `/api/health`
- `/api/readiness`
- `/api/voice`
- `/api/truthfulness`
- `/api/frame/front`
- `/api/frame/rear_left`
- `/api/frame/rear_right`

## Safety Boundary

RC10.3 does not modify fusion logic, sensor drivers, camera mapping, YOLO inference internals, TTC/risk/alert logic, or old RC main scripts. Alerts remain off. STM32 is not controlled.
