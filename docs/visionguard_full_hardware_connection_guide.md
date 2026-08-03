# VisionGuard 全硬件连接指南

## 1. 当前已接硬件

| 模块 | 当前状态 | 接口 | 说明 |
| --- | --- | --- | --- |
| front_main | REAL | USB `/dev/video4` | 头盔正前方主视角，95 度无畸变前摄 |
| rear_left | REAL | USB `/dev/video0` | 左后盲区摄像头 |
| rear_right | REAL | USB `/dev/video2` | 右后盲区摄像头 |
| HUD | REAL | HDMI | OpenCV HUD 窗口输出到 HDMI/桌面环境 |
| OpenVINO YOLO | REAL | 软件模型 | `models/yolov8n_openvino_model/yolov8n.xml`，CPU 推理，类别已过滤 |

## 2. 未到硬件

| 模块 | 当前状态 | 计划接口 | 说明 |
| --- | --- | --- | --- |
| BNO080/BNO085 | MOCK | CON3 I2C0 | 姿态、四元数、角速度、线性加速度 |
| SDAM 22m TOF | MOCK | USB-TTL 或 I2C1 | 距离测量，先调协议再接入融合 |
| LD2410B | MOCK | USB-TTL，后期 CON3 UART | 人体存在、运动/静止目标 |
| AI 语音模块 | MOCK | USB/UART/I2C/I2S 视模块决定 | start/stop/left/right/warning_ack 等命令 |

## 3. DK-2500 CON3 40Pin 说明

DK-2500 的 CON3 40Pin 调试接口不是 40 个普通 GPIO。它是电源、GND、GPIO、I2C、UART、SPI、I2S、PWM 混合接口。每个引脚必须按功能使用，不能随意把电源脚、1.8V 脚或专用总线脚当普通 IO。

## 4. CON3 关键引脚表

| Pin | 功能 | 用途提示 |
| --- | --- | --- |
| 1 | 3.3V | BNO080/BNO085 推荐供电 |
| 2 / 4 | 5V | 仅给需要 5V 的模块供电，注意 IO 电平 |
| 17 | 1.8V | 不要误当 3.3V 或 5V |
| 6 / 9 / 14 / 20 / 25 / 30 / 34 / 39 | GND | 所有外设必须共地 |
| 3 / 5 | I2C1_DAT / I2C1_CLK | 预留给语音模块或 SDAM I2C 版本 |
| 27 / 28 | I2C0_DAT / I2C0_CLK | BNO080/BNO085 优先使用 |
| 8 / 10 | UART TX / UART RX | 后期可接 LD2410B 或 SDAM UART，TX/RX 必须交叉 |
| 11 / 36 | RTS / CTS | UART 硬件流控预留 |
| 19 / 21 / 23 / 24 | GSPI MOSI/MISO/CLK/CS | SPI 外设预留 |
| 32 | PWM0 / GPIO25 | 蜂鸣器、震动马达、LED 控制信号预留 |
| 12 / 35 / 38 / 40 | I2S BCLK/SYNC/SDI/SDO | 语音模块 I2S 方案预留 |

## 5. BNO080/BNO085 接线

| BNO080/BNO085 | DK-2500 CON3 | 说明 |
| --- | --- | --- |
| VCC | Pin 1 3.3V | 不能接 5V |
| GND | Pin 30 GND | 与开发板共地 |
| SDA | Pin 27 I2C0_DAT | I2C0 数据线 |
| SCL | Pin 28 I2C0_CLK | I2C0 时钟线 |
| INT | Pin 29 GPIO11 | 预留，中断脚后续使用 |
| RST | Pin 31 GPIO12 | 预留，复位脚后续使用 |

接入步骤：断电接线，开机后运行 `scripts/check_i2c_devices.py --scan --bus 0`，目标地址通常为 `0x4A` 或 `0x4B`，再运行 `scripts/test_bno080.py --real`。

## 6. LD2410B 接线

初期建议使用 USB-TTL，不建议第一步直接接 CON3 UART。先确认协议、波特率和电平。

后期迁移到 CON3 UART 时：

| LD2410B | DK-2500 CON3 | 说明 |
| --- | --- | --- |
| TX | Pin 10 UART RX | TX/RX 交叉 |
| RX | Pin 8 UART TX | TX/RX 交叉 |
| GND | 任意 GND | 必须共地 |
| VCC | 5V 或 3.3V | 按模块手册确认 |

注意：如果模块是 5V TTL 输出，不要直接进入 3.3V IO，必要时加电平转换。

## 7. SDAM TOF 接线

SDAM 22m TOF 根据模块版本选择 UART 或 I2C。当前建议优先 USB-TTL 调通协议，再考虑接入 CON3。

- UART：先 USB-TTL，默认规划 `/dev/ttyUSB_tof`，921600 bps。
- CON3 UART：可复用 Pin 8/10，但不能和 LD2410B 同时占用同一个 UART。
- I2C：可考虑 I2C1，SDA -> Pin 3，SCL -> Pin 5。
- 供电和通信电平必须以模块手册为准。

## 8. AI 语音模块接线

语音模块优先考虑 USB 或 USB-TTL，方便协议调试。后期可按模块能力选择：

- UART：适合简单命令串口输出。
- I2C1：Pin 3/5，适合控制类设备。
- I2S：Pin 12 BCLK，Pin 35 SYNC，Pin 38 SDI，Pin 40 SDO，适合音频流。

## 9. 蜂鸣器 / 震动马达 / LED 预留

不要用 GPIO 直接驱动大电流负载。蜂鸣器、震动马达、强光 LED 必须使用 MOSFET、三极管或驱动板，并加合适的限流和续流保护。PWM0 Pin 32 可预留为控制信号，但不能直接带大电流。

## 10. 安全注意事项

- 断电接线。
- 3.3V 传感器不要接 5V。
- Pin 17 是 1.8V，不要误当普通电源。
- 所有外设必须共地。
- UART TX/RX 必须交叉。
- 未确认电平前，先用 USB-TTL，不要直接接板载 IO。
- 不要热插拔裸线传感器。
- 不要让 5V 信号直接进入 3.3V IO。
- 三路 USB 摄像头尽量使用独立 USB 口，避免无源 HUB。
- 每接一个新硬件，先跑独立测试脚本，再改 `hardware.yaml`，最后进主 demo。

## Updated Sensor Priority: T-MINI PLUS LiDAR

The current hardware plan now treats T-MINI PLUS 360 degree 2D LiDAR as the main distance-sensing radar. It should be brought up first in mock software, then by USB-TTL at 230400 baud after hardware arrives.

SDAM TOF and HLK-LD2410B remain legacy optional modules. They are not removed from software, but they are no longer the primary distance/obstacle sensing path.

Development recommendation:

- Keep three cameras on stable USB ports.
- Use a powered USB hub for T-MINI PLUS USB-TTL and voice module during development if USB ports are limited.
- Keep BNO080/BNO085 on CON3 I2C0.
- Use MOSFET/driver modules for vibration motors, buzzer, and LED.
