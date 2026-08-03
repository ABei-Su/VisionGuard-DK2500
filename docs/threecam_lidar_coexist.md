# Three-Camera + T-MINI PLUS LiDAR Coexist Test

`scripts/test_threecam_lidar_coexist.py` 是独立硬件共存测试脚本，只验证三路 USB 摄像头和 T-MINI PLUS LiDAR 能否同时读取。它不接入 YOLO，不接入 `run_visionguard_demo.py`，也不修改任何摄像头配置。

## 当前硬件映射

| 模块 | 设备 | 说明 |
| --- | --- | --- |
| front_main | `/dev/video0` | 前方主摄 |
| rear_left | `/dev/video2` | 左后摄像头 |
| rear_right | `/dev/video4` | 右后摄像头 |
| T-MINI PLUS LiDAR | `/dev/ttyUSB0` | CP2102 USB-UART，230400 baud |

摄像头统一请求参数：

- FOURCC: `MJPG`
- Width: `1280`
- Height: `720`
- FPS: `30`

LiDAR 参数：

- Port: `/dev/ttyUSB0`
- Baud: `230400`
- Min distance filter: `250 mm`
- Start command: `A5 60`
- Stop command: `A5 65`

## Headless 测试

只打印日志，不弹窗：

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/test_threecam_lidar_coexist.py --seconds 30 --headless
```

每秒输出：

```text
front_fps left_fps right_fps lidar_packets lidar_points nearest_mm front_mm left_mm right_mm back_mm
```

## 显示测试

在远程桌面或本地桌面终端运行：

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/test_threecam_lidar_coexist.py --seconds 30 --show
```

`--show` 会显示三摄拼接画面，显示布局保持 16:9，不会强行拉伸画面：

- 整体 canvas：`1280x1080`。
- 上方：front_main，区域 `1280x720`。
- 左下：rear_left，区域 `640x360`。
- 右下：rear_right，区域 `640x360`。
- 每路画面使用等比例缩放，空白区域用黑边 padding 填充。
- LiDAR 最近距离与前/左/右/后距离叠加在 front_main 底部信息条上，尽量少遮挡画面。

可以用 `--display-scale` 缩放显示窗口，例如 `0.75` 会把 `1280x1080` 缩小到 `960x810`：

```bash
python scripts/test_threecam_lidar_coexist.py --seconds 30 --show --display-scale 0.75
```

按 `q`、`Q` 或 `Esc` 可以提前退出。

如果当前终端没有 `DISPLAY`，脚本会自动退回 headless 模式，避免 OpenCV Qt 崩溃。

## 可选参数

```bash
python scripts/test_threecam_lidar_coexist.py \
  --seconds 30 \
  --show \
  --front /dev/video0 \
  --left /dev/video2 \
  --right /dev/video4 \
  --lidar-port /dev/ttyUSB0 \
  --display-scale 0.75
```

## 退出与资源释放

脚本退出时会：

1. release 三个 OpenCV `VideoCapture`。
2. 关闭 T-MINI PLUS LiDAR。
3. LiDAR close 时发送 `A5 65` 停止扫描。
4. 如果打开了 OpenCV 窗口，则销毁窗口。

## 注意

- 本脚本不运行 YOLO。
- 本脚本不修改 `configs/hardware.yaml`。
- 本脚本不修改 `run_visionguard_demo.py`。
- 本脚本用于检查 USB 带宽、摄像头稳定性和 LiDAR 串口读取是否能共存。
