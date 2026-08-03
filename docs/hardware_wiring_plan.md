# VisionGuard 硬件连接方案

本文档用于 DK-2500 Ubuntu 24.04 开发板真实硬件接入前的接线和安全检查。当前工程仍以 Python 原型为主，建议逐个硬件接入，保持未接入模块继续使用 mock。

## 硬件接口分配

| 模块 | 接口 | Linux 设备/地址 | 默认参数 | 说明 |
| --- | --- | --- | --- | --- |
| 前置 USB 摄像头 | USB 3.2 Type-A | `/dev/video0` | MJPG, 1280x720/1920x1080 | 逻辑用途：前方视野 |
| 后置 USB 摄像头 | USB 3.2 Type-A | `/dev/video1` | MJPG, 1280x720 | 逻辑用途：后方盲区 |
| BNO080/BNO085 IMU | I2C | `0x4B`，备用 `0x4A` | I2C bus 1 | 必须 3.3V 供电 |
| SDAM 22m TOF | UART via USB-TTL | `/dev/ttyUSB_tof` | 921600bps, 8N1 | GPIO 下拉进入 UART 模式 |
| LD2410B 雷达 | UART via USB-TTL | `/dev/ttyUSB_radar` | 256000bps, 8N1 | 24G 人体存在/运动检测 |
| AI 语音模块 | UART/I2C 预留 | `/dev/ttyUSB_voice` 或 I2C | 先 mock | 后续按模块协议接入 |
| HUD | HDMI | HDMI 显示器 | OpenCV 窗口 | 可用 `--no-hud` 无窗口运行 |

## 推荐接线原则

1. 先接 USB 摄像头，不接低压传感器，确认 `/dev/video0` 和 `/dev/video1` 稳定。
2. 再接 BNO080/BNO085，确认 3.3V、GND、SDA、SCL，严禁接 5V。
3. 再接 SDAM TOF，通过 USB-TTL 接 DK-2500，确认 TX/RX 交叉连接和共地。
4. 再接 LD2410B，通过 USB-TTL 接 DK-2500，确认波特率为 256000。
5. 最后接语音模块和 OpenVINO YOLO，避免多个新变量同时引入。

## 供电注意事项

- BNO080/BNO085 使用 3.3V 供电，不能接 5V。
- USB-TTL 模块的电平要与传感器 UART 电平匹配，优先使用 3.3V TTL。
- 所有 UART 设备必须共地：DK-2500/USB-TTL GND 与传感器 GND 连接。
- 不确定模块供电电压时，先查模块丝印和手册，不要直接上电。
- 多个 USB 设备同时接入时，注意 DK-2500 USB 口供电能力；必要时使用有源 USB Hub。

## 串口安全注意事项

- UART TX/RX 一般需要交叉：模块 TX 接 USB-TTL RX，模块 RX 接 USB-TTL TX。
- 不要把 RS232 电平直接接到 TTL 串口。
- 不要把 5V TTL 直接接到只支持 3.3V 的模块 RX。
- Linux 下建议给稳定设备创建 udev 规则，把实际 `/dev/ttyUSBx` 映射为 `/dev/ttyUSB_tof`、`/dev/ttyUSB_radar`。

## I2C 安全注意事项

- 确认 I2C 上拉电压为 3.3V。
- 同一 I2C 总线上设备地址不能冲突。
- 接线较长时降低 I2C 频率或缩短线缆。
- 使用 `i2cdetect -y 1` 扫描前确认模块已正确供电。

## 推荐真实接入顺序

1. USB 摄像头
2. BNO080/BNO085 IMU
3. SDAM 22m TOF
4. LD2410B 雷达
5. AI 语音模块
6. OpenVINO YOLO

每接入一个模块，只把该模块在 `configs/hardware.yaml` 或 `configs/hardware_real_example.yaml` 中切到 `mode: real`，其他模块继续 mock。
