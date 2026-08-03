# T-MINI PLUS LiDAR Radar View

`scripts/lidar_radar_view.py` 是 T-MINI PLUS 的独立 OpenCV 可视化工具。它只打开 LiDAR 串口或 mock 数据源，不接入三摄、不接入 YOLO，也不修改主程序。

## 功能

- 600x600 OpenCV 雷达图。
- 中心点表示雷达。
- 1m、2m、3m 圆环。
- FRONT / LEFT / RIGHT / BACK 方向线。
- 点云按角度和距离投影。
- 显示 `nearest/front/left/right/back` 距离。
- 根据最近距离显示 `SAFE / WARNING / DANGER`。
- real 模式退出时自动发送 `A5 65` 停止扫描。

## Mock 演示

不需要真实 LiDAR：

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/lidar_radar_view.py --mode mock
```

如果在普通桌面终端运行，窗口会一直显示，按 `q`、`Q` 或 `Esc` 退出。
在非交互执行环境中，脚本会自动运行约 3 秒后退出，便于自动验证。

## Real 模式

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/lidar_radar_view.py --mode real --port /dev/ttyUSB0 --baud 230400 --min-distance-mm 180
```

real 模式复用 `src/visionguard/lidar/tmini_plus.py`：

1. 打开 `/dev/ttyUSB0`。
2. 设置 `DTR=True`。
3. 发送 `A5 65` 停止。
4. 清空缓存。
5. 发送 `A5 60` 开始扫描。
6. 解析 `AA 55` 点云包。
7. 退出时发送 `A5 65` 停止扫描。

## 参数

```bash
python scripts/lidar_radar_view.py \
  --mode real \
  --port /dev/ttyUSB0 \
  --baud 230400 \
  --min-distance-mm 180 \
  --warn-mm 1000 \
  --danger-mm 500 \
  --angle-offset-deg 0
```

参数说明：

- `--mode real/mock`：真实串口或 mock。
- `--port`：默认 `/dev/ttyUSB0`。
- `--baud`：默认 `230400`。
- `--min-distance-mm`：过滤过近噪声点，默认 `180`。
- `--warn-mm`：WARNING 阈值，默认 `1000`。
- `--danger-mm`：DANGER 阈值，默认 `500`。
- `--angle-offset-deg`：后续安装方向校准，默认 `0`。
- `--seconds`：可选自动退出时间；普通桌面终端默认一直运行。

## 颜色

- 绿色点：安全距离。
- 黄色点：小于 `warn-mm`。
- 红色点：小于 `danger-mm`。

## 注意

- 本工具不修改 `run_visionguard_demo.py`。
- 本工具不读取摄像头。
- 本工具不运行 YOLO。
- 如果没有 `DISPLAY`，脚本会进入 headless 文本模式并打印距离状态，不会调用 OpenCV 窗口导致 Qt 崩溃。
