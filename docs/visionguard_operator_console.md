# VisionGuard Operator Console

`scripts/visionguard_operator_console.py` is the V2 upper-computer UI / operator console for VisionGuard. It is intended for competition and product-style demonstrations of three-camera vision, 360 degree LiDAR ranging, YOLO object detection, and fused risk awareness.

It is not a hardware self-test script and it does not replace the existing stable HUD scripts.

## Hardware Wiring

- DK-2500 USB port 1: front main camera
- DK-2500 USB port 2: USB hub
  - rear left camera
  - rear right camera
  - T-mini Plus LiDAR

## Device Mapping

| Module | Device | Parameters |
| --- | --- | --- |
| front_main | `/dev/video0` | MJPG, 1280x720, 30fps |
| rear_left | `/dev/video2` | MJPG, 1280x720, 30fps |
| rear_right | `/dev/video4` | MJPG, 1280x720, 30fps |
| T-mini Plus LiDAR | `/dev/ttyUSB0` | 230400 baud |

## Recommended Stable Run

```bash
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_operator_console.py \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras front \
  --yolo-device CPU
```

This keeps YOLO on the front camera only and is the recommended stable demo mode.

## Three-Camera YOLO

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8
```

Three-camera YOLO uses round-robin scheduling. The console submits at most one camera frame per scheduling step, stores the latest detections per camera, and reuses detections until `--detection-ttl-sec` expires.

## MOCK Three-Camera YOLO

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --display-scale 0.75 \
  --yolo-mode mock \
  --yolo-cameras all
```

Mock detections are camera-specific:

- front: person / car
- left: bicycle / person
- right: motorcycle / car

## Headless Test

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --headless \
  --seconds 30 \
  --yolo-mode auto \
  --yolo-cameras all
```

Headless logs print one status line per second with risk, FPS, YOLO detections, LiDAR distances, and LiDAR packet/point counts.

## MobaXterm Display

OpenCV windows require a graphical display:

```bash
echo $DISPLAY
```

If `DISPLAY` or `WAYLAND_DISPLAY` is not available, the console automatically falls back to headless mode to avoid OpenCV/Qt crashes over SSH.

## Performance Notes

- Default recommendation: `--yolo-cameras front`.
- Three-camera YOLO is available with `--yolo-cameras all`.
- YOLO defaults to CPU, not NPU.
- If three-camera YOLO is too heavy, increase `--rear-yolo-every-n`, increase `--front-yolo-every-n`, or reduce `--max-yolo-fps`.
- The console never runs all three cameras through YOLO on the same frame.

## Risk Logic

LiDAR is primary and YOLO is auxiliary:

- LiDAR nearest <= `danger_mm`: `DANGER`
- LiDAR nearest <= `warn_mm`: `WARNING`
- LiDAR nearest > `warn_mm`: `SAFE`
- no valid LiDAR: `UNKNOWN`
- LiDAR `DANGER` + high-risk YOLO object: `LiDAR close + object detected`
- LiDAR `WARNING` + object in the active sector: upgraded to `DANGER`
- LiDAR `SAFE` + object: stays `SAFE`, shows `OBJECT DETECTED`
- LiDAR `UNKNOWN` + object: `WARNING`

High-risk YOLO classes:

```text
person, bicycle, car, motorcycle, bus, truck
```

UI actions:

- `SAFE`: `ROUTE CLEAR`
- `WARNING`: `SLOW DOWN / CHECK SIDE`
- `DANGER`: `BRAKE / AVOID`
- `UNKNOWN`: `SENSOR WAITING`

## Existing Scripts To Keep

- `scripts/test_threecam_lidar_coexist.py`: hardware coexistence self-test.
- `scripts/visionguard_hud_threecam_lidar.py`: stable non-YOLO HUD.
- `scripts/visionguard_hud_threecam_lidar_yolo.py`: stable front-camera YOLO HUD.

Do not delete or replace them.

## Validation Commands

```bash
python3 -m compileall -q src scripts tests
```

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --headless \
  --seconds 20 \
  --yolo-mode off
```

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --headless \
  --seconds 20 \
  --yolo-mode mock \
  --yolo-cameras all
```

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --headless \
  --seconds 20 \
  --yolo-mode auto \
  --yolo-cameras front \
  --yolo-device CPU
```

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --headless \
  --seconds 20 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8
```

Window mock test:

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --display-scale 0.75 \
  --seconds 30 \
  --yolo-mode mock \
  --yolo-cameras all
```

Window auto test:

```bash
.venv/bin/python scripts/visionguard_operator_console.py \
  --display-scale 0.75 \
  --seconds 30 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8
```
