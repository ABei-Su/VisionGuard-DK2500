# VisionGuard Three-Camera + LiDAR + YOLO HUD Prototype

`scripts/visionguard_hud_threecam_lidar_yolo.py` 是下一阶段演示用的三摄 + T-mini Plus LiDAR + YOLO HUD 原型。YOLO 只叠加在 `FRONT_MAIN /dev/video0` 主摄画面上，`rear_left` 和 `rear_right` 只显示普通摄像头画面，不运行 YOLO。

## 当前硬件接线

- DK-2500 USB口1：主摄像头
- DK-2500 USB口2：USB拓展坞
  - 左后摄像头
  - 右后摄像头
  - T-mini Plus LiDAR

## 当前设备映射

| 模块 | 设备 | 参数 |
| --- | --- | --- |
| front_main | `/dev/video0` | MJPG, 1280x720, 30fps |
| rear_left | `/dev/video2` | MJPG, 1280x720, 30fps |
| rear_right | `/dev/video4` | MJPG, 1280x720, 30fps |
| T-mini Plus LiDAR | `/dev/ttyUSB0` | CP2102 USB-UART, 230400 baud |

## 推荐运行命令

```bash
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_hud_threecam_lidar_yolo.py --display-scale 0.75 --yolo-mode auto
```

默认 YOLO device 是 `CPU`，不默认使用 NPU。NPU 后续单独优化，本脚本第一版优先稳定演示。

## Headless 测试

```bash
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_hud_threecam_lidar_yolo.py --headless --seconds 30 --yolo-mode auto
```

每秒日志包含：

```text
status front_fps left_fps right_fps yolo_mode yolo_device yolo_fps yolo_detections nearest_mm front_mm left_mm right_mm back_mm lidar_packets lidar_points
```

## 关闭 YOLO

```bash
.venv/bin/python scripts/visionguard_hud_threecam_lidar_yolo.py --display-scale 0.75 --yolo-mode off
```

HUD 显示 `YOLO: OFF`，不加载模型，不推理。

## MOCK YOLO

```bash
.venv/bin/python scripts/visionguard_hud_threecam_lidar_yolo.py --display-scale 0.75 --yolo-mode mock
```

HUD 显示 `YOLO: MOCK`，不加载真实模型，只在主摄上生成少量模拟检测框，用于调试显示样式。

## REAL YOLO

```bash
.venv/bin/python scripts/visionguard_hud_threecam_lidar_yolo.py \
  --display-scale 0.75 \
  --yolo-mode real \
  --yolo-model models/yolov8n_openvino_model/yolov8n.xml \
  --yolo-device CPU
```

`real` 模式必须成功加载真实模型；如果模型不存在或 OpenVINO 加载失败，脚本会清晰报错并退出。

## AUTO YOLO

`auto` 模式会按顺序自动寻找模型：

1. `models/*.xml`
2. `models/**/*.xml`
3. `models/*.onnx`
4. `models/**/*.onnx`
5. `configs/hardware.yaml` 中已有 YOLO 模型路径

如果找到模型并加载成功，HUD 显示 `YOLO: REAL`；如果找不到模型或加载失败，自动降级为 `YOLO: AUTO->OFF`，HUD 不会崩溃。

## MobaXterm 图形显示说明

窗口版依赖当前终端有可用图形显示环境：

```bash
echo $DISPLAY
```

如果有输出，并且 MobaXterm 的 X11 server 正常运行，OpenCV 才能弹出窗口。如果没有 `DISPLAY` 或 `WAYLAND_DISPLAY`，脚本会自动切换到 headless 模式，避免 Qt/OpenCV 在 SSH 环境下崩溃。

## HUD 布局

- 顶部状态栏：显示 `VisionGuard HUD`、`THREE-CAM + LiDAR + YOLO` 和 `SAFE / WARNING / DANGER / UNKNOWN`。
- 主摄区域：显示 `FRONT_MAIN /dev/video0`，叠加 YOLO 检测框，并显示 YOLO 模式、device、YOLO fps 和检测数量。
- 左下区域：显示 `REAR_LEFT /dev/video2`，不运行 YOLO。
- 中下区域：显示 `REAR_RIGHT /dev/video4`，不运行 YOLO。
- 右下区域：显示 T-mini Plus 小雷达图，包含 1m / 2m / 3m 圆环和 FRONT / LEFT / RIGHT / BACK 方向线。
- 底部信息栏：显示 HUD status、三摄 fps、YOLO fps、YOLO detections、LiDAR packets/points、nearest/front/left/right/back 和 min/warn/danger 阈值。

## 风险融合逻辑

第一版以 LiDAR 为主，YOLO 为辅：

- LiDAR `DANGER`：HUD `DANGER`
- LiDAR `WARNING`：HUD `WARNING`
- LiDAR `SAFE` + YOLO 检测到 person / bicycle / car / motorcycle / bus / truck：HUD 仍为 `SAFE`，旁边显示 `OBJECT DETECTED`
- LiDAR `UNKNOWN` + YOLO 检测到目标：HUD `WARNING`
- LiDAR 无有效距离且 YOLO 无目标：HUD `UNKNOWN`

## 与现有脚本的关系

- `scripts/visionguard_hud_threecam_lidar.py` 是不带 YOLO 的稳定正式 HUD，应保留。
- `scripts/test_threecam_lidar_coexist.py` 是硬件共存自检脚本，应保留用于诊断。
- `scripts/visionguard_hud_threecam_lidar_yolo.py` 是新的 YOLO 版 HUD 原型，不替换前两个脚本。
- 本脚本不修改 `run_visionguard_demo.py`，不修改 YOLO/OpenVINO 旧文件，不改变摄像头设备映射。
