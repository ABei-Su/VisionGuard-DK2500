# VisionGuard 项目交接总结

## 1. 项目目标

VisionGuard 是一个头盔式智能感知系统原型，目标是在 DK-2500 开发板上通过三路摄像头、OpenVINO YOLO、IMU、TOF 激光测距、LD2410B 雷达、语音交互模块和 HUD 显示，为骑行或行走场景提供前方风险、后方盲区和近距离障碍物提醒。

当前阶段重点不是 ROS2，也不是完整量产系统，而是一个可运行、可演示、可逐个接入真实硬件的 Python 原型工程。当前已经停靠在稳定节点：三摄 REAL + YOLO REAL + IMU/TOF/RADAR/VOICE MOCK。

## 2. 今天已经完成的内容

### 环境准备

- DK-2500 Ubuntu 24.04 开发环境可用。
- VS Code Remote SSH 开发流程可用。
- Codex CLI 可用。
- Python venv 可用。
- 基础依赖、OpenCV、PyYAML、pyserial、pytest 等已可用。

### 三摄真实接入

- `front_main` 已真实接入 `/dev/video4`。
- `rear_left` 已真实接入 `/dev/video0`。
- `rear_right` 已真实接入 `/dev/video2`。
- 三摄 HUD 调试模式可显示三路画面。
- 主 HUD 中前方主画面显示 `front_main`，右侧显示两个后视小窗。

### OpenVINO 与 YOLO

- OpenVINO 已安装。
- 当前 available device 为 CPU。
- YOLO ONNX 模型已准备：`models/yolov8n.onnx`。
- YOLO OpenVINO IR 模型已准备：`models/yolov8n_openvino_model/yolov8n.xml` 和 `.bin`。
- ONNX 独立推理测试已通过。
- OpenVINO IR 独立推理测试已通过。
- YOLO REAL 已接入主系统。
- 当前主系统只对 `front_main` 做真实 YOLO。
- `rear_left` 和 `rear_right` 暂时只显示画面，不做 YOLO。

### HUD 与类别过滤

- HUD 已显示 `YOLO [REAL]`。
- 检测框来自真实模型，不是 mock。
- `allowed_classes` 已启用，只保留交通/安全相关类别。
- 已过滤 `tv`、`toilet`、`chair`、`cup` 等无关类别。

### 快照与交付包

- 已生成三摄稳定快照。
- 已生成 YOLO 单路测试快照。
- 已生成三摄 + YOLO REAL + 类别过滤最终稳定快照。
- 已生成 deliverables 交付包。

## 3. 当前硬件状态

| 模块 | 状态 | 设备/接口 | 说明 |
| --- | --- | --- | --- |
| front_main | REAL | `/dev/video4` | 头盔前方主摄，95 度无畸变摄像头 |
| rear_left | REAL | `/dev/video0` | 头盔左后方摄像头，120 度摄像头 |
| rear_right | REAL | `/dev/video2` | 头盔右后方摄像头，120 度摄像头 |
| YOLO | REAL | OpenVINO CPU | 模型为 `models/yolov8n_openvino_model/yolov8n.xml` |
| IMU | MOCK | BNO080/BNO085 I2C0 预留 | 真实硬件尚未到手 |
| TOF | MOCK | SDAM UART/I2C 预留 | 真实硬件尚未到手 |
| RADAR | MOCK | LD2410B UART 预留 | 真实硬件尚未到手 |
| VOICE | MOCK | USB/UART/I2C/I2S 预留 | 真实硬件尚未到手 |
| HUD | REAL | HDMI/OpenCV 窗口 | 主 HUD 和三摄调试 HUD 可用 |

## 4. 当前软件状态

| 路径 | 说明 |
| --- | --- |
| `configs/hardware.yaml` | 当前硬件和 mock/real 配置中心 |
| `src/visionguard` | Python 原型主包 |
| `src/visionguard/yolo/openvino_yolo.py` | 主系统 OpenVINO YOLO 推理模块 |
| `scripts` | 测试、检查、demo、交付脚本 |
| `docs` | 硬件规划、OpenVINO 接入、状态和交接文档 |
| `tests` | pytest 基础回归测试 |
| `models` | YOLO ONNX 和 OpenVINO IR 模型 |
| `snapshots` | 已验证阶段快照 |
| `deliverables` | 答辩和交接交付包 |

## 5. 当前最终配置

`configs/hardware.yaml` 应保持：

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

yolo:
  mode: real
  model: models/yolov8n_openvino_model/yolov8n.xml
  device: CPU
  conf: 0.25
  input_size: 640
  camera: front_main
  allowed_classes:
    - person
    - bicycle
    - car
    - motorcycle
    - bus
    - truck
    - traffic light
    - stop sign

imu:
  mode: mock
tof:
  mode: mock
radar:
  mode: mock
voice:
  mode: mock
```

## 6. 当前验证命令

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/check_openvino_env.py
python scripts/run_all_mock.py
python scripts/run_visionguard_demo.py --duration 5 --no-hud
python scripts/run_visionguard_demo.py --duration 30 --log-every 1
python -m pytest -q
```

## 7. 当前快照和交付包

当前最终稳定快照：

```text
snapshots/visionguard_threecam_yolo_real_filtered_20260525_001413.tar.gz
```

其它重要快照：

```text
snapshots/visionguard_three_real_cameras_20260524_225447.tar.gz
snapshots/visionguard_yolo_single_test_passed_20260524_235021.tar.gz
```

当前交付包：

```text
deliverables/visionguard_threecam_yolo_real_package.tar.gz
```

此外可能存在更新的最终阶段交付包：

```text
deliverables/visionguard_final_stage_package.tar.gz
```

## 8. 还没完成的内容

- BNO080/BNO085 IMU 未接入真实硬件。
- SDAM TOF 未接入真实硬件。
- LD2410B 未接入真实硬件。
- 语音模块未接入真实硬件。
- 真实多传感器融合未完成。
- 头盔实装未完成。
- 供电方案未完成。
- 防水、防震、散热未完成。

这些模块在硬件未到手前只能保留 mock、接口、文档、仿真和检查脚本，不能写成“已完成 real”。

## 9. 后续开发顺序

### P0 当前版本维护

- 不破坏三摄映射。
- 不破坏 YOLO REAL。
- 保持 allowed_classes。
- 每次大改前做 snapshots。

### P1 IMU

- 等 BNO080/BNO085 到货。
- 按 CON3 I2C0 接线。
- 运行 i2cdetect。
- 运行 `scripts/test_bno080.py`。
- 稳定后 `imu.mode: mock -> real`。

### P2 TOF

- 确认 SDAM TOF 模块接口。
- 优先 USB-TTL 或 I2C1。
- 运行 `scripts/test_tof_sdam.py`。
- 稳定后 `tof.mode: mock -> real`。

### P3 雷达

- LD2410B 优先 USB-TTL。
- 运行 `scripts/test_ld2410b.py`。
- 稳定后 `radar.mode: mock -> real`。

### P4 语音

- 确认 USB/UART/I2C/I2S 接口。
- 运行 `scripts/test_voice.py`。
- 稳定后 `voice.mode: mock -> real`。

### P5 多传感器融合

- YOLO REAL + IMU REAL + TOF REAL + RADAR REAL。
- 优化风险等级算法。
- 优化 HUD 告警策略。

### P6 头盔实装

- 线束整理。
- 供电方案。
- 外壳固定。
- 防震。
- 防水。
- 散热。

## 10. 新 Codex 接手注意事项

- 先读 `AGENTS.md`。
- 先读 `docs/new_codex_start_prompt.md`。
- 在用户确认前不要改代码。
- 不要改三摄映射。
- 不要把未到硬件改成 real。
- 不要删除快照。
- 不要删除 models。
- 不要删除 deliverables。
- 不要升级 numpy/opencv/openvino。
- 不要引入 ROS2。
- 不要重构主流程。
- 不要让 `rear_left` / `rear_right` 参与 YOLO，除非用户明确要求并确认性能方案。

## 新硬件规划补充：T-MINI PLUS 主测距方案

当前新的硬件路线已经调整：T-MINI PLUS 360 度 2D LiDAR 成为 VisionGuard 后续主测距雷达，用于 360 度距离、最近障碍物、左右后盲区接近和 HUD 雷达小地图。

SDAM TOF 和 HLK-LD2410B 不再是主线传感器，保留为 legacy optional module：代码不删除，配置保持 mock/optional，未来如果需要单点测距或人体微动检测，可以重新启用。

已新增软件预留：

- `src/visionguard/lidar/`：T-MINI PLUS mock/real UART 框架。
- `scripts/test_tmini_plus_lidar.py`：LiDAR 独立测试脚本。
- `src/visionguard/fusion/spatial_awareness.py`：YOLO + LiDAR + IMU + Voice + legacy TOF/RADAR 融合。
- `src/visionguard/alert/`：震动马达、蜂鸣器、LED 提醒模块框架。
- `scripts/test_alert.py`：实体提醒 dry-run/mock 测试。
- `docs/tmini_plus_lidar_bringup.md`、`docs/updated_hardware_architecture.md`、`docs/spatial_fusion_design.md`：新硬件规划文档。

重要状态：由于 T-MINI PLUS、实体提醒模块、语音模块、BNO080/BNO085 真实硬件仍未完成接入，`lidar`、`alert`、`voice`、`imu` 默认仍必须保持 mock。
