# DK-2500 CON3 40Pin 引脚规划

## 1. CON3 接口性质

DK-2500 的 CON3 40Pin 调试接口不是 40 个普通 GPIO，而是电源、地、GPIO、I2C、UART、SPI、I2S、PWM 混合接口。VisionGuard 后续传感器可以从 CON3 接入，但不能随便把每个脚都当普通 IO 使用。接线前必须确认每个引脚的复用功能、电压、电平兼容性和系统设备映射。

## 2. CON3 关键引脚

| Pin | 功能 | VisionGuard 备注 |
| --- | --- | --- |
| 1 | 3.3V | 3.3V 传感器优先供电，例如 BNO080/BNO085 |
| 2 | 5V | 仅给确认支持 5V 的模块供电 |
| 4 | 5V | 仅给确认支持 5V 的模块供电 |
| 17 | 1.8V | 不要误当 3.3V 或 5V 使用 |
| 6 / 9 / 14 / 20 / 25 / 30 / 34 / 39 | GND | 外设必须共地 |
| 3 | I2C1_DAT / GPIO1 | I2C1 SDA，预留给语音模块或第二个 I2C 设备 |
| 5 | I2C1_CLK / GPIO2 | I2C1 SCL，预留给语音模块或第二个 I2C 设备 |
| 27 | I2C0_DAT / GPIO10 | I2C0 SDA，优先给 BNO080/BNO085 |
| 28 | I2C0_CLK / GPIO24 | I2C0 SCL，优先给 BNO080/BNO085 |
| 8 | UART TX(SIO) | 板端 UART TX |
| 10 | UART RX(SIO) | 板端 UART RX |
| 11 | RTS(SIO) | UART RTS，预留 |
| 36 | CTS(SIO) | UART CTS，预留 |
| 19 | GSPI_MOSI | SPI MOSI，当前预留 |
| 21 | GSPI_MISO | SPI MISO，当前预留 |
| 23 | GSPI_CLK | SPI CLK，当前预留 |
| 24 | GSPICS0 / GPIO22 | SPI CS0 或 GPIO22，当前预留 |
| 32 | PWM0 / GPIO25 | PWM 或 GPIO25，当前预留 |
| 12 | I2S BCLK / GPIO18 | I2S BCLK，语音模块后续可评估 |
| 35 | I2S_SYNC / GPIO14 | I2S SYNC，语音模块后续可评估 |
| 38 | I2S SDI / GPIO27 | I2S SDI，语音模块后续可评估 |
| 40 | I2S SDO / GPIO28 | I2S SDO，语音模块后续可评估 |

## 3. VisionGuard 固定引脚分配方案

### A. BNO080 / BNO085 IMU

优先使用 I2C0。

| BNO080/BNO085 | DK-2500 CON3 | 说明 |
| --- | --- | --- |
| VCC | Pin 1 3.3V | 不能接 5V |
| GND | Pin 30 GND | 共地 |
| SDA | Pin 27 I2C0_DAT | I2C0 数据线 |
| SCL | Pin 28 I2C0_CLK | I2C0 时钟线 |
| INT | 预留 Pin 29 GPIO11 | 后续中断输入 |
| RST | 预留 Pin 31 GPIO12 | 后续复位控制 |

说明：BNO080/BNO085 不能接 5V 供电；第一阶段先用 I2C 接入；地址预计为 `0x4A` 或 `0x4B`，后续通过 `i2cdetect` 扫描确认。

### B. I2C1 预留

I2C1 预留给语音模块或第二个 I2C 设备。

| 信号 | DK-2500 CON3 | 说明 |
| --- | --- | --- |
| SDA | Pin 3 I2C1_DAT | I2C1 数据线 |
| SCL | Pin 5 I2C1_CLK | I2C1 时钟线 |
| VCC | 按模块要求接 3.3V 或 5V | 先确认模块电压 |
| GND | 任意 GND | 必须共地 |

### C. LD2410B 雷达

初期推荐 USB-TTL 调试，不建议一开始直接接 CON3。

后期如迁移到 CON3 UART：

| LD2410B | DK-2500 CON3 | 说明 |
| --- | --- | --- |
| TX | Pin 10 UART RX | TX/RX 交叉 |
| RX | Pin 8 UART TX | TX/RX 交叉 |
| GND | CON3 GND | 必须共地 |
| VCC | 按模块要求接 5V 或 3.3V | 先确认模块供电和 IO 电平 |

说明：UART 必须 TX/RX 交叉；未确认电平前，先使用 USB-TTL；如果模块是 5V TTL，要注意 DK-2500 IO 电平兼容性，必要时加电平转换。

### D. SDAM 22m TOF

根据模块版本选择 UART 或 I2C：

| 方案 | 接口 | 说明 |
| --- | --- | --- |
| UART 调试 | USB-TTL | 优先方案，便于抓数据和确认协议 |
| CON3 UART | Pin 8 / Pin 10 | 可复用板载 UART，但不能同时和 LD2410B 占用同一 UART |
| I2C | Pin 3 / Pin 5 I2C1 | 如模块支持 I2C，可考虑 I2C1 |

按模块手册确认供电电压和通信电平。

### E. AI 语音模块

初期推荐 USB 或 USB-TTL。后期可研究 I2C1、UART 或 I2S。

如果走 I2S，可参考：

| I2S 信号 | DK-2500 CON3 |
| --- | --- |
| BCLK | Pin 12 I2S BCLK |
| SYNC | Pin 35 I2S_SYNC |
| SDI | Pin 38 I2S SDI |
| SDO | Pin 40 I2S SDO |

### F. 三路摄像头

三路摄像头全部走 USB，不走 CON3。

| 摄像头 | 接口 | 当前设备 |
| --- | --- | --- |
| front_main | USB | `/dev/video4` |
| rear_left | USB | `/dev/video0` |
| rear_right | USB | `/dev/video2` |

### G. HUD

HUD 走 HDMI，不走 CON3。

## 4. 安全注意事项

- 断电接线。
- 3.3V 传感器不要接 5V。
- 1.8V Pin 17 不要误当 3.3V 或 5V。
- 所有外设必须共地。
- UART TX/RX 要交叉连接。
- 未确认电平前不要直接接板载 IO。
- 优先用 USB-TTL 调通协议，再迁移到板载 UART。
- 三摄像头尽量使用 DK-2500 独立 USB 口，避免无源 HUB。
- 不要热插拔裸线传感器。
- 不要让 5V 信号直接进入 3.3V IO。
- 不确定的接口先拍照、查表、测电压，再接线。

## 5. 后续硬件接入顺序

1. 第一阶段：三摄 USB，已完成。
2. 第二阶段：BNO080/BNO085 IMU，I2C0。
3. 第三阶段：SDAM TOF，USB-TTL 或 I2C1。
4. 第四阶段：LD2410B 雷达，USB-TTL 或 CON3 UART。
5. 第五阶段：语音模块，USB/UART/I2C/I2S 视模块决定。
6. 第六阶段：真实 YOLO/OpenVINO。
7. 第七阶段：多传感器融合与头盔实装。
