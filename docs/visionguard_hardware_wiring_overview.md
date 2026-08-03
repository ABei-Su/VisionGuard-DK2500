# VisionGuard 硬件总接线概览

## 1. 当前真实硬件状态

- `front_main = REAL /dev/video4`：95 度无畸变前摄。
- `rear_left = REAL /dev/video0`：左后 120 度摄像头。
- `rear_right = REAL /dev/video2`：右后 120 度摄像头。
- `IMU/TOF/RADAR/VOICE = MOCK`。
- `YOLO = REAL`，当前使用 OpenVINO CPU 和 `models/yolov8n_openvino_model/yolov8n.xml`。

## 2. 三摄安装建议

- `front_main` 安装在头盔正前方，负责主视角。
- `rear_left` 安装在头盔左后方，负责左后盲区。
- `rear_right` 安装在头盔右后方，负责右后盲区。
- 三摄方案不是严格 360 度全景，但覆盖前方、左后盲区、右后盲区。
- 真正 360 度需要更多摄像头或鱼眼环视拼接。
- 当前方案更适合英特尔杯原型验证：接口简单、功耗可控、代码复杂度可控。

## 3. 传感器接入表

| 模块 | 当前状态 | 推荐接口 | 目标设备名/地址 | 备注 |
| --- | --- | --- | --- | --- |
| front_main | REAL | USB | `/dev/video4` | 95 度无畸变前摄 |
| rear_left | REAL | USB | `/dev/video0` | 左后 120 度摄像头 |
| rear_right | REAL | USB | `/dev/video2` | 右后 120 度摄像头 |
| BNO080/BNO085 | MOCK | CON3 I2C0 | `0x4A` 或 `0x4B` | 3.3V 供电，后续接入 |
| SDAM TOF | MOCK | USB-TTL 或 I2C1 | `/dev/ttyUSB_tof` 或 I2C 地址 | 先调协议，再切 real |
| LD2410B | MOCK | USB-TTL，后续 CON3 UART | `/dev/ttyUSB_radar` | 256000bps |
| AI voice module | MOCK | USB/UART/I2C/I2S | `/dev/ttyUSB_voice` 或 I2C/I2S | 视模块协议决定 |
| HUD | REAL 显示链路 | HDMI | OpenCV window | 可用 `--no-hud` 无窗口运行 |
| OpenVINO YOLO | REAL | OpenVINO runtime | `models/yolov8n_openvino_model/yolov8n.xml` | 当前只对 front_main 推理 |

## 4. 当前软件配置对应关系

`configs/hardware.yaml` 当前应保持：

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

## 5. 后续真实硬件接入原则

每接入一个真实硬件时：

1. 先跑单独测试脚本。
2. 再把对应模块从 `mock` 改成 `real`。
3. 再跑 `python scripts/run_visionguard_demo.py --duration 10 --no-hud`。
4. 再跑 HUD。
5. 每完成一个阶段就做 `snapshots/` 快照。

## Updated Sensor Priority: T-MINI PLUS LiDAR

The current hardware plan now treats T-MINI PLUS 360 degree 2D LiDAR as the main distance-sensing radar. It should be brought up first in mock software, then by USB-TTL at 230400 baud after hardware arrives.

SDAM TOF and HLK-LD2410B remain legacy optional modules. They are not removed from software, but they are no longer the primary distance/obstacle sensing path.

Development recommendation:

- Keep three cameras on stable USB ports.
- Use a powered USB hub for T-MINI PLUS USB-TTL and voice module during development if USB ports are limited.
- Keep BNO080/BNO085 on CON3 I2C0.
- Use MOSFET/driver modules for vibration motors, buzzer, and LED.
