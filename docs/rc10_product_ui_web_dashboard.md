# RC10 Product UI And Web Dashboard

RC10 adds a product-style local console and a browser dashboard. It does not
replace RC8/RC9 runtime validation and does not modify fusion rules, sensor
drivers, YOLO model loading, or alert policy.

## Local Product Console

Run:

```bash
bash scripts/run_rc10_product_console.sh
```

The console defaults to a 1920x1080 product layout. It shows final risk, LiDAR,
H30 pose, G60 GNSS, YOLO, health, recording, and truthfulness flags.

Safety defaults:

- Alerts are OFF.
- STM32 is not controlled by DK2500.
- G60 no-fix contributes no risk.
- H30 yaw is display-only.
- G60 course is display-only.

## Web Dashboard

Run:

```bash
bash scripts/run_rc10_web_dashboard.sh
```

Open:

- Local DK2500: `http://127.0.0.1:8008`
- Windows host on the same network: `http://<DK2500_IP>:8008`

If network access fails, first test on DK2500:

```bash
curl http://127.0.0.1:8008/api/state
```

The web dashboard uses Python standard-library `http.server` plus static
HTML/CSS/JS in `web_static/rc10`. It does not use Flask, FastAPI, npm, React,
CDN, or internet map APIs.

## Read-Only APIs

- `/api/state`
- `/api/health`
- `/api/sensors`
- `/api/yolo`
- `/api/risk`
- `/api/demo`
- `/api/frame/front`
- `/api/frame/rear_left`
- `/api/frame/rear_right`

There is no alert trigger API, no STM32 control API, and no voice command API.

## Truthfulness

The dashboard always exposes truthfulness flags:

- outdoor validation = NOT VERIFIED
- G60 outdoor first fix = NOT VERIFIED
- LiDAR open-field validation = NOT VERIFIED
- manual ground truth = NO unless accepted human labels exist
- custom model trained = NO
- mAP/precision/recall = NOT VERIFIED
- voice protocol confirmed = NO until a real protocol is documented

