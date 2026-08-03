# VisionGuard Python Prototype

VisionGuard is a DK-2500 based smart helmet perception prototype. It remains a plain Python project, not a ROS2 workspace. The current stable version keeps a real three-camera pipeline and real OpenVINO YOLO online while IMU, TOF, RADAR, and VOICE stay in mock mode until hardware arrives.

## Current Hardware Status

| Module | Status | Device / Interface | Notes |
| --- | --- | --- | --- |
| `front_main` | REAL | `/dev/video4` | 1080P 2.8mm 95 deg low-distortion front camera |
| `rear_left` | REAL | `/dev/video0` | left rear 120 deg blind-zone camera |
| `rear_right` | REAL | `/dev/video2` | right rear 120 deg blind-zone camera |
| IMU | MOCK | BNO080/BNO085 I2C reserved | not connected yet |
| TOF | MOCK | SDAM UART/I2C reserved | not connected yet |
| RADAR | MOCK | LD2410B UART reserved | not connected yet |
| VOICE | MOCK | UART/I2C/I2S reserved | not connected yet |
| YOLO | REAL | OpenVINO CPU | `models/yolov8n_openvino_model/yolov8n.xml`, allowed classes enabled |

The HUD and logs explicitly mark each module as `REAL` or `MOCK`, so the current demo does not confuse simulated detections or sensor values with real measurements.

## Three-Camera Mapping

The current `configs/hardware.yaml` mapping must stay stable:

```yaml
cameras:
  front_main:
    mode: real
    device: /dev/video4
  rear_left:
    mode: real
    device: /dev/video0
  rear_right:
    mode: real
    device: /dev/video2

imu:
  mode: mock
tof:
  mode: mock
radar:
  mode: mock
voice:
  mode: mock
yolo:
  mode: real
  model: models/yolov8n_openvino_model/yolov8n.xml
  device: CPU
```

Check the live mapping with:

```bash
source .venv/bin/activate
python scripts/list_cameras.py
```

## Install

Ubuntu 24.04 usually needs the venv package first:

```bash
sudo apt update
sudo apt install -y python3.12-venv
cd /home/su/桌面/visionguard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Optional I2C scan tools:

```bash
sudo apt install -y i2c-tools
```

Optional OpenVINO dependencies are intentionally separate from the main requirements:

```bash
python -m pip install -r requirements-openvino.txt
```

## Stable Commands

Run the mock self-check:

```bash
source .venv/bin/activate
python scripts/run_all_mock.py
```

Run the current mixed real/mock demo without a window:

```bash
python scripts/run_visionguard_demo.py --duration 30 --no-hud --log-every 1
```

Run the three-camera HUD debug layout:

```bash
python scripts/run_visionguard_demo.py --duration 30 --camera-layout-debug --log-every 1
```

In HUD mode, press `q`, `Q`, or `Esc` to exit cleanly.

## REAL / MOCK Status

At startup, the demo prints module modes such as:

```text
FRONT_MAIN=REAL REAR_LEFT=REAL REAR_RIGHT=REAL IMU=MOCK TOF=MOCK RADAR=MOCK VOICE=MOCK YOLO=MOCK
```

The HUD also marks camera panes and sensor panels with `[REAL]` or `[MOCK]`. Mock YOLO labels are prefixed with `MOCK`, for example `MOCK person 3.2m`.

## Single Module Tests

```bash
python scripts/test_camera.py --camera front_main --real --frames 30
python scripts/test_camera.py --camera rear_left --real --frames 30
python scripts/test_camera.py --camera rear_right --real --frames 30
python scripts/test_bno080.py --mock
python scripts/test_tof_sdam.py --mock
python scripts/test_ld2410b.py --mock
python scripts/test_voice.py --mock
python scripts/test_yolo.py --mock
python scripts/test_fusion.py
python scripts/test_hud.py --duration 10
```

Hardware discovery helpers:

```bash
python scripts/list_cameras.py
python scripts/check_system_env.py
python scripts/test_serial_ports.py
python scripts/test_i2c.py
```

If an SSH terminal has no desktop display, do not use `--preview`; use `--frames` or the demo `--no-hud` mode instead.

## OpenVINO / YOLO Preparation

YOLO is currently `real` in `configs/hardware.yaml`. Use this checker to verify the optional OpenVINO environment:

```bash
source .venv/bin/activate
python scripts/check_openvino_env.py
```

OpenVINO is not part of `requirements.txt` because it is an optional heavier dependency. Install it only for the YOLO bring-up stage:

```bash
python -m pip install -r requirements-openvino.txt
```

Put YOLO models in `models/`. The current plan supports `.onnx` and OpenVINO IR `.xml/.bin` files. Start with `CPU`, validate single-camera `front_main` inference, and only then consider `GPU`, `NPU`, or `AUTO`.

More detail: [docs/openvino_yolo_bringup.md](docs/openvino_yolo_bringup.md)

## DK-2500 CON3 Pin Planning

CON3 is a mixed 40-pin debug connector with power, ground, GPIO, I2C, UART, SPI, I2S, and PWM functions. It is not a block of 40 generic GPIO pins.

Use the dedicated pin plan before connecting BNO080/BNO085, SDAM TOF, LD2410B, or voice hardware:

- [docs/dk2500_con3_pin_plan.md](docs/dk2500_con3_pin_plan.md)
- [docs/visionguard_hardware_wiring_overview.md](docs/visionguard_hardware_wiring_overview.md)
- [docs/hardware_bringup_checklist.md](docs/hardware_bringup_checklist.md)

## Next Stage Route

Recommended order:

1. Keep the three-camera mapping stable and create snapshots before large changes.
2. Run `scripts/check_openvino_env.py`.
3. Prepare a YOLO `.onnx` or OpenVINO IR model under `models/`.
4. Add and validate a single `front_main` OpenVINO inference test while `yolo.mode` remains `mock`.
5. After the independent test is stable, switch only `yolo.mode` to `real`.
6. Bring up BNO080/BNO085 on CON3 I2C0.
7. Bring up SDAM TOF, LD2410B radar, and the voice module one at a time.
8. Refine real multi-sensor fusion and helmet-mounted HUD behavior.

Detailed task list: [docs/next_tasks.md](docs/next_tasks.md)

## Common Issues

### No Camera

Run:

```bash
python scripts/list_cameras.py
ls -l /dev/video*
```

Check the configured camera `device` values. In real mode, the code logs a warning and can fall back to mock frames if a camera cannot open.

### No Serial Permission

Add your user to `dialout`, then log out and back in:

```bash
sudo groupadd -f i2c
sudo usermod -aG video,dialout,i2c $USER
groups
```

Check devices:

```bash
python scripts/test_serial_ports.py
ls -l /dev/ttyUSB*
```

### No I2C Permission Or Tool

Install tools and check bus visibility:

```bash
sudo apt install -y i2c-tools
python scripts/test_i2c.py
```

BNO080/BNO085 must be powered from 3.3V, not 5V.

### OpenCV Window Cannot Display

Remote SSH sessions may not have a desktop display. Use:

```bash
python scripts/run_visionguard_demo.py --duration 30 --no-hud
python scripts/test_hud.py --no-window
```

### OpenVINO Not Installed

The YOLO module remains mock-safe if OpenVINO is missing or the model file is absent. Run the checker first:

```bash
python scripts/check_openvino_env.py
```

## Quality Checks

```bash
python3 -m compileall -q src scripts tests
python scripts/run_all_mock.py
python scripts/run_visionguard_demo.py --duration 5 --no-hud
python -m pytest -q
```

## Current Final Stage

Current stable stage:

- `front_main`: REAL `/dev/video4`
- `rear_left`: REAL `/dev/video0`
- `rear_right`: REAL `/dev/video2`
- `YOLO`: REAL OpenVINO IR model on CPU
- `allowed_classes`: person, bicycle, car, motorcycle, bus, truck, traffic light, stop sign
- `IMU / TOF / RADAR / VOICE`: MOCK until hardware arrives

Useful commands:

```bash
source .venv/bin/activate
python scripts/visionguard_status_report.py
python scripts/run_visionguard_demo.py --duration 30 --log-every 1
python scripts/run_visionguard_demo.py --duration 30 --camera-layout-debug --log-every 1
python scripts/check_openvino_env.py
python scripts/check_next_hardware_ready.py
python scripts/run_scenario_replay.py --scenario pedestrian_close --duration 20 --output data/pedestrian_close.mp4
python scripts/export_demo_scenarios.py
python scripts/build_deliverables.py
```

To temporarily fall back to YOLO mock, edit `configs/hardware.yaml`:

```yaml
yolo:
  mode: real
  model: models/yolov8n_openvino_model/yolov8n.xml
  device: CPU
```

Then verify:

```bash
python scripts/run_visionguard_demo.py --duration 5 --no-hud
```

## Codex / New Session Handoff

If switching accounts, starting a new Codex session, or handing the project to another developer, read these first:

- [AGENTS.md](AGENTS.md)
- [docs/new_codex_start_prompt.md](docs/new_codex_start_prompt.md)
- [docs/PROJECT_HANDOFF_SUMMARY.md](docs/PROJECT_HANDOFF_SUMMARY.md)
- [docs/latest_status_report.txt](docs/latest_status_report.txt)

Current stable state:

- Three cameras are REAL.
- YOLO is REAL.
- `allowed_classes` is enabled.
- IMU / TOF / RADAR / VOICE are MOCK.

Before the user confirms the next task, a new Codex session should not modify any file.

## Updated Pre-hardware Architecture

Current stable base remains unchanged:

- `front_main` REAL `/dev/video4`
- `rear_left` REAL `/dev/video0`
- `rear_right` REAL `/dev/video2`
- YOLO REAL on `front_main` only
- YOLO `allowed_classes` enabled
- IMU / LiDAR / TOF / RADAR / VOICE / ALERT mock or legacy until hardware arrives

New planning layer:

- T-MINI PLUS 360 degree 2D LiDAR is the main future distance radar.
- SDAM TOF and HLK-LD2410B are legacy optional modules.
- Alert framework reserves left/right vibration motors, active buzzer, and LED.
- Spatial awareness fuses YOLO, LiDAR, IMU, voice, and legacy sensors.

Useful new commands:

```bash
python scripts/test_tmini_plus_lidar.py --mode mock --frames 5
python scripts/run_visionguard_demo.py --duration 5 --no-hud --lidar-mock-scenario rear_left_vehicle_approaching
python scripts/test_alert.py --mode mock --pattern danger --duration 1 --dry-run
python scripts/check_usb_topology.py
python scripts/check_next_hardware_ready.py
```

New docs:

- `docs/tmini_plus_lidar_bringup.md`
- `docs/updated_hardware_architecture.md`
- `docs/spatial_fusion_design.md`
