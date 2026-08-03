# VisionGuard Three-Camera + LiDAR HUD Prototype

`scripts/visionguard_hud_threecam_lidar.py` 是当前项目演示用的正式 HUD 界面原型。它独立运行，不接入 `run_visionguard_demo.py`，当前不叠加 YOLO，只预留 front_main 上的 YOLO 显示区域。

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

## 推荐窗口运行

```bash
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_hud_threecam_lidar.py --display-scale 0.75
```

默认参数：

- front_main: `/dev/video0`
- rear_left: `/dev/video2`
- rear_right: `/dev/video4`
- lidar_port: `/dev/ttyUSB0`
- lidar_baud: `230400`
- camera: `MJPG 1280x720 30fps`
- canvas: `1280x1080`
- display_scale: `0.75`

按 `q`、`Q` 或 `Esc` 可以退出；`Ctrl+C` 也会安全退出。退出时会释放三个 `VideoCapture`，并关闭 T-mini Plus LiDAR，LiDAR 关闭流程会发送 `A5 65` 停止扫描。

## Headless 运行

不弹窗口，只每秒打印 HUD 状态日志：

```bash
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_hud_threecam_lidar.py --headless --seconds 30
```

每秒日志包含：

```text
status front_fps left_fps right_fps nearest_mm front_mm left_mm right_mm back_mm lidar_packets lidar_points
```

`--seconds 0` 表示一直运行，直到手动退出；`--seconds >0` 表示运行指定秒数后自动退出，方便演示前自检。

## MobaXterm 图形显示说明

窗口版依赖当前终端有可用图形显示环境：

```bash
echo $DISPLAY
```

如果有输出，并且 MobaXterm 的 X11 server 正常运行，OpenCV 才能弹出窗口。如果没有 `DISPLAY` 或 `WAYLAND_DISPLAY`，脚本会自动切换到 headless 模式，避免 Qt/OpenCV 在 SSH 环境下崩溃。

## HUD 布局

- 顶部状态栏：显示 `VisionGuard HUD`、`THREE-CAM + LiDAR` 和 `SAFE / WARNING / DANGER / UNKNOWN` 状态。
- 主摄区域：显示 `FRONT_MAIN /dev/video0`，预留 `YOLO: RESERVED / OFF`，当前不接 YOLO。
- 左下区域：显示 `REAR_LEFT /dev/video2`。
- 中下区域：显示 `REAR_RIGHT /dev/video4`。
- 右下区域：显示 T-mini Plus 300x300 小雷达图，包含 1m / 2m / 3m 圆环和 FRONT / LEFT / RIGHT / BACK 方向线。
- 底部信息栏：显示 nearest/front/left/right/back、三摄 fps、LiDAR packets/points 和 min/warn/danger 阈值。

LiDAR 点云颜色规则：

- `distance <= danger_mm`：红色
- `danger_mm < distance <= warn_mm`：黄色
- `distance > warn_mm`：绿色

风险状态规则：

- `nearest_mm <= danger_mm`：`DANGER`
- `nearest_mm <= warn_mm`：`WARNING`
- `nearest_mm > warn_mm`：`SAFE`
- 没有有效 LiDAR 距离：`UNKNOWN`，雷达区显示 `LiDAR WAITING`

## 常用参数

```bash
.venv/bin/python scripts/visionguard_hud_threecam_lidar.py \
  --front /dev/video0 \
  --left /dev/video2 \
  --right /dev/video4 \
  --lidar-port /dev/ttyUSB0 \
  --lidar-baud 230400 \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --display-scale 0.75 \
  --min-distance-mm 250 \
  --warn-mm 1000 \
  --danger-mm 500 \
  --angle-offset-deg 0
```

`--angle-offset-deg` 用于后续头盔安装后校正 LiDAR 方向。

## 与现有脚本的关系

- `scripts/test_threecam_lidar_coexist.py` 是硬件共存测试脚本，必须保留，用于诊断 USB 带宽、三摄读取和 LiDAR 串口共存。
- `scripts/visionguard_hud_threecam_lidar.py` 是演示用 HUD 原型脚本，不替代共存测试脚本。
- 当前暂不接 YOLO，之后再把 YOLO 检测框叠加到 `front_main` 区域。
- 本脚本不修改 `run_visionguard_demo.py`，不修改 YOLO/OpenVINO，不改变摄像头设备映射。
