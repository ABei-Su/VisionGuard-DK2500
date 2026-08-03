# VisionGuard Demo Recording

This note covers recording the Operator Console V2 demo from `scripts/visionguard_operator_console_v2.py`.

## 30-Second Demo Video

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --seconds 30 \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --record \
  --record-path data/demo_recordings/visionguard_algorithm_v2.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_algorithm_v2.jpg
```

Output:

- video: `data/demo_recordings/visionguard_algorithm_v2.mp4`
- screenshot: `data/demo_recordings/visionguard_algorithm_v2.jpg`

## Headless Recording

Use this when running over SSH or MobaXterm without a working OpenCV display:

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --headless \
  --seconds 30 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --record \
  --record-path data/demo_recordings/visionguard_algorithm_v2_headless.mp4
```

The recording uses the internal 1600x900 canvas. `--display-scale` only affects the preview window; it does not affect video size. Use `--record-scale` to change recording size.

## Screenshot Only

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --headless \
  --seconds 5 \
  --yolo-mode mock \
  --yolo-cameras all \
  --class-profile riding \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_algorithm_v2_mock.jpg
```

## Recommended Competition Demo

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --seconds 30 \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8 \
  --record \
  --record-path data/demo_recordings/visionguard_algorithm_v2.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_algorithm_v2.jpg
```

If the UI feels slow, use `--yolo-cameras front`, `--max-yolo-fps 8`, or increase `--rear-yolo-every-n`.

