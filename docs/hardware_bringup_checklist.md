# VisionGuard 真实硬件逐个接入检查清单

建议每次只接入一个新硬件，确认测试脚本通过后再进入下一步。所有命令默认在工程根目录执行：

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
```

## 0. 系统环境检查

```bash
python scripts/check_system_env.py
```

成功现象：依赖、配置文件、设备节点和用户组信息以 `PASS/WARN/FAIL` 输出。

失败排查：
- 缺 Python 包：`pip install -r requirements.txt`
- 缺权限组：`bash scripts/setup_permissions.sh` 后重新登录
- 设备节点不存在：检查接线、供电、USB 口和内核识别

## 1. USB 摄像头检查

```bash
ls -l /dev/video*
v4l2-ctl --list-devices  # 如未安装：sudo apt install -y v4l-utils
python scripts/list_cameras.py
python scripts/test_camera.py --camera front --real --preview
python scripts/test_camera.py --camera rear --real --preview
```

成功现象：
- `/dev/video0` 和 `/dev/video1` 存在。
- `list_cameras.py` 能列出 OpenCV 可打开的索引。
- preview 窗口显示前/后摄画面。

失败排查：
- 无 `/dev/video*`：检查 USB 线、摄像头供电、`dmesg -w`。
- 权限不足：确认用户在 `video` 组，重新登录后再试。
- 打不开窗口：Remote SSH 下加 `--no-hud` 或在本地 HDMI 桌面运行。

## 2. I2C 总线检查

```bash
ls -l /dev/i2c-*
sudo apt install -y i2c-tools
python scripts/test_i2c.py
i2cdetect -y 1
```

成功现象：能看到 `/dev/i2c-1`，扫描结果出现 `4b` 或 `4a`。

失败排查：
- 没有 `/dev/i2c-*`：检查 BIOS/内核 I2C 使能。
- 没看到地址：检查 3.3V、GND、SDA、SCL、地址跳线。
- 权限不足：加入 `i2c` 组或临时用 sudo 扫描。

## 3. BNO080/BNO085 检查

```bash
python scripts/test_bno080.py --real
```

成功现象：日志持续输出 roll/pitch/yaw、加速度和角速度。

失败排查：
- 提示库未安装：第一阶段可接受，驱动接口已保留；后续安装 BNO08x Python 库。
- I2C 找不到：回到 I2C 总线检查。
- 数据全 0：确认 real 模式是否已切换、传感器是否被系统识别。

## 4. 串口权限检查

```bash
ls -l /dev/ttyUSB*
python scripts/test_serial_ports.py
groups
```

成功现象：能看到 USB-TTL 设备，当前用户在 `dialout` 组。

失败排查：
- 无 `/dev/ttyUSB*`：检查 USB-TTL、线缆、`dmesg -w`。
- Permission denied：执行 `bash scripts/setup_permissions.sh` 后重新登录。
- 设备名变化：先用实际 `/dev/ttyUSB0` 测试，再创建 udev 别名。

## 5. SDAM 22m TOF 检查

```bash
python scripts/test_tof_sdam.py --real
```

成功现象：串口能打开，协议确认后输出有效 `distance_m`。

失败排查：
- 串口打不开：检查 `/dev/ttyUSB_tof` 是否存在或改为实际设备名。
- 无数据：检查 TX/RX 是否交叉、GND 是否共地、GPIO 是否进入 UART 模式。
- CRC 错误：确认真实帧格式、波特率 921600、8N1。

## 6. LD2410B 雷达检查

```bash
python scripts/test_ld2410b.py --real
```

成功现象：串口能打开，检测到人体存在时 human/moving/static 状态变化。

失败排查：
- 串口打不开：检查 `/dev/ttyUSB_radar` 或实际设备名。
- 无数据：确认波特率 256000、TX/RX/GND。
- 数据异常：确认模块当前固件协议和输出模式。

## 7. 语音模块检查

```bash
python scripts/test_voice.py --mock
python scripts/test_voice.py --real
```

成功现象：mock 模式周期输出 `start/stop/left/right/rear_view/warning_ack`；real 模式按模块协议输出 command。

失败排查：
- 真实模块协议未接入：先保持 `voice.mode: mock`。
- 串口打不开：检查 `/dev/ttyUSB_voice`、波特率和权限。

## 8. OpenVINO YOLO 检查

```bash
python scripts/test_yolo.py --mock
python -m pip install -r requirements-openvino.txt
python scripts/test_yolo.py --real
```

成功现象：mock 模式输出模拟检测框；real 模式模型存在时加载 OpenVINO 并推理。

失败排查：
- OpenVINO 未安装：先继续 mock。
- 模型不存在：检查 `configs/hardware.yaml` 中 `yolo.model_path`。
- 输出为空：确认模型输入尺寸、后处理格式和类别表。

## 推荐完整 bring-up 顺序

```bash
python scripts/check_system_env.py
python scripts/list_cameras.py
python scripts/test_camera.py --camera front --real --preview
python scripts/test_camera.py --camera rear --real --preview
python scripts/test_i2c.py
python scripts/test_bno080.py --real
python scripts/test_serial_ports.py
python scripts/test_tof_sdam.py --real
python scripts/test_ld2410b.py --real
python scripts/test_voice.py --mock
python scripts/test_yolo.py --mock
```
