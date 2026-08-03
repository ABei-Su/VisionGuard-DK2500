# VisionGuard RC12 Helmet-Mounted

VisionGuard 是面向 2026 年英特尔杯嵌入式 AI 专题赛开发的多传感器城市设施巡检与安全预警原型。系统运行于 Intel DK-2500，将三路 USB 摄像头、二维 LiDAR、H30 姿态模块、G60 GNSS、YOLO/OpenVINO 推理、本地 Product Console 和 Web Dashboard 汇总到同一套可追溯状态模型中。

本仓库公开 2026 年 VisionGuard 的程序源码、配置、测试、Web 前端、固件样例和工程文档。运行日志、现场影像、数据集、历史快照、打包产物、第三方模型权重及来源不明的演示图片不随源码发布。

## 当前硬件映射

| 模块 | 当前接口 | 说明 |
| --- | --- | --- |
| `front_main` | `/dev/video4` | 主摄，YOLO 实时推理来源 |
| `rear_left` | `/dev/video0` | 左后摄，显示层保持既有方向校正 |
| `rear_right` | `/dev/video2` | 右后摄，显示层保持既有方向校正 |
| YDLIDAR T-mini Plus | `/dev/serial/by-id/...CP2102...`，230400 | 真实点云、回波、最近距离、扇区和聚类 |
| WHEELTEC H30 | `/dev/serial/by-id/...5A9B013328...`，460800 | 只读姿态；yaw 为显示信息，不进入核心风险融合 |
| WHEELTEC G60 | `/dev/serial/by-id/...5A9B010507...`，9600 | 只读 NMEA；室内 no-fix 时不贡献风险 |
| YOLO/OpenVINO | `front_main` | 默认使用仓库外提供的 YOLOv8n OpenVINO IR，可按设备选择 CPU/NPU/AUTO |
| AI Voice | USB/IIC 协议探索 | 只读探测预备，不构成语音控制闭环 |
| Nano/Arduino | 独立报警端 | 不宣称由 DK-2500 完成控制闭环 |

设备节点会随机器和 USB 拓扑变化。公开配置保留了开发机的参考 by-id，部署时应按本机枚举结果调整。

## 主要能力

- 三路摄像头异步采集、stale 检测和局部重连。
- YDLIDAR T-mini Plus 360 度点云、回波、nearest、sectors 和 clusters 状态。
- H30 只读姿态显示与 G60 read-only NMEA 状态汇总。
- YOLO/OpenVINO 端侧目标检测、中文类别摘要和 bbox 叠加。
- 多源状态融合、风险等级、软件告警及事件记录。
- 中文 Product Console 与 Web Dashboard/API。
- 数据记录、伪标注复核和 YOLO 导出流程入口。
- Readiness Matrix 与 Truthfulness Flags。

## 工程结构

```text
src/visionguard/    核心运行时、传感器、融合、UI、Web、告警和语音协议模块
scripts/            运行入口、硬件探测、测试、数据与报告工具
configs/            硬件、演示、安全和真实性策略配置
web_static/         Web Dashboard 静态前端
tests/              自动化测试
firmware/           独立扩展板固件样例
docs/               设计、bring-up、演示和真实性说明
data/               仅跟踪小型 mock/回放文本；现场媒体不发布
assets/             仅跟踪来源说明；用户图片不发布
models/             模型获取说明；模型权重不发布
```

## 安装

推荐 Ubuntu 24.04 和 Python 3.12：

```bash
git clone https://github.com/ABei-Su/VisionGuard-DK2500.git
cd VisionGuard-DK2500
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-openvino.txt
```

OpenVINO 与 NPU 驱动是否可用取决于 DK-2500 系统环境。先运行：

```bash
python scripts/check_openvino_env.py
python scripts/list_cameras.py --max-index 8
```

## 模型准备

模型文件不随源码发布。按 [models/README.md](models/README.md) 准备以下文件：

```text
models/yolov8n_openvino_model/yolov8n.xml
models/yolov8n_openvino_model/yolov8n.bin
```

模型及其权重适用各自上游许可证，本仓库的 MIT 许可证不改变第三方模型、数据或依赖的许可证。

## 运行

启动本地 Product Console：

```bash
./scripts/run_rc12_helmet_product_console.sh --lang zh --display-scale 0.85
```

启动 Web Dashboard：

```bash
./scripts/run_rc12_helmet_web_dashboard.sh
```

本机默认访问：

```text
http://127.0.0.1:8016/
```

运行基础检查：

```bash
python -m compileall src scripts
python -m pytest -q
```

更完整的比赛演示流程见 [docs/demo_12_tasks_operation_guide.md](docs/demo_12_tasks_operation_guide.md)。

## 真实性边界

- G60 室内 `no-fix` 是可解释状态；不伪造经纬度，且 no-fix 不参与风险。
- 当前仓库不声称完成外场 GNSS first-fix 验证。
- COCO 基线模型和伪标注流程不等于专用模型训练完成。
- 未提供人工真值评估集时，不声称 mAP、precision 或 recall 已验证。
- 离线车辆图片推理不作为实时道路主摄识别证据。
- AI Voice 当前属于只读协议探索/后续扩展，不触发告警或硬件控制。
- Nano/Arduino 是独立扩展端，不宣称 DK-2500 已控制该端形成闭环。
- LiDAR 室内实时回波可演示，但不把开阔地专项验证写成已完成。

## 开源范围

VisionGuard 自有源码以 [MIT License](LICENSE) 发布。以下内容不包含在本仓库中：

- Python 虚拟环境和依赖副本；
- 模型权重和生成的 OpenVINO 二进制文件；
- 现场摄像头截图、视频、串口日志和设备报告；
- 数据集、伪标注图片和人工证据材料；
- 历史快照、交付压缩包及本地备份；
- 未确认再分发许可的第三方演示图片。

公开部署前请自行核对所使用硬件 SDK、模型、图片、数据和字体的许可证。
