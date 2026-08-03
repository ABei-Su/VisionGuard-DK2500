# VisionGuard：基于 Intel DK-2500 的多传感器城市设施智能巡检与产品化展示系统完整说明

文档版本：2026-06-23  
项目目录：`/home/su/桌面/visionguard`  
当前定义版本：`VisionGuard RC12 Indoor Productized Multi-Layer Showcase Version`  
适用范围：Intel DK-2500 当前工程状态、室内验证结果、产品化 UI/Web 展示能力、readiness 管理与后续真实外场/训练/语音协议接入边界。

---

# 1. 项目总览

VisionGuard 是一个面向城市设施智能巡检、机器人/移动平台感知治理、近距离安全态势监测的多传感器融合原型系统。当前项目运行在 Intel DK-2500 平台上，已经完成从底层多传感器接入、异步实时处理、YOLO/OpenVINO/NPU 推理，到本地 Product Console、Web Dashboard、数据集采集、伪标注复核、readiness 管理和展示报告的完整室内工程化闭环。

当前项目定位不是“已完成真实外场部署的产品”，而是：

- 室内已验证的多传感器智能巡检系统。
- 产品化本地 UI / Web Dashboard 展示平台。
- 可记录、可复核、可导出、可汇报的 demo/showcase 系统。
- 对外场、数据、标注、训练、评估、语音协议接入保持真实边界的 readiness 管理系统。

当前版本可定义为：

`VisionGuard RC12 Indoor Productized Multi-Layer Showcase Version`

核心能力包括：

- 三路 USB 摄像头感知。
- YDLIDAR T-mini Plus LiDAR 距离、扇区、近距风险感知。
- WHEELTEC H30 惯导姿态读取、显示、记录和姿态风险上下文。
- WHEELTEC G60 GNSS/GPS/北斗状态读取与室内 no-fix 管理。
- YOLO + OpenVINO / Intel NPU 实时目标检测链路。
- RC8 异步实时 runtime 和多 worker 状态快照。
- LiDAR / H30 / G60 / YOLO / risk 的多传感器融合展示。
- 本地 OpenCV Product Console。
- Python 标准库 `http.server` + 静态 HTML/CSS/JS 的 Web Dashboard。
- Recording / Dataset capture / pseudo label review / YOLO export scaffold。
- Field / Dataset / Annotation / Training / Evaluation readiness。
- AI Voice USB read-only workbench。
- Truthfulness flags 和 showcase/final report。

当前必须明确的未完成边界：

- 外场 G60 first fix 尚未验证。
- LiDAR 开阔地验证尚未完成。
- 人工标注尚未完成。
- 专用 YOLO 模型训练尚未完成。
- mAP / precision / recall 尚未验证。
- AI 语音模块协议尚未确认。
- STM32 告警硬件未接入 DK2500。
- alerts 默认 OFF。
- demo 数据、pseudo labels、readiness/scaffold 不能对外表述为真实外场验证或真实训练成果。

---

# 2. 当前硬件系统

## 2.1 Intel DK-2500 计算平台

当前系统运行在 Intel DK-2500 平台上。项目工作目录为：

`/home/su/桌面/visionguard`

当前 Python 环境使用项目内虚拟环境：

`.venv`

当前工程使用 OpenVINO / Intel NPU 做 YOLO real 推理。RC8 之后的多轮验证中，YOLO real/NPU 总链路已恢复并通过；RC10 到 RC12 的 Product Console 和 Web Dashboard 均保留 YOLO runtime / device / latency / detections 的展示能力。

注意：

- 当前文档不写具体 CPU 型号，因为项目文件中没有稳定可引用的 CPU 型号事实。
- 统一表述为 Intel DK-2500 平台。
- 不修改 OpenVINO、NPU、YOLO 模型加载底层。
- 不下载新模型。
- 不声称已训练专用模型。

## 2.2 三路摄像头

当前工程稳定映射：

- `front_main = /dev/video0`
- `rear_left = /dev/video2`
- `rear_right = /dev/video4`

三路摄像头用于本地 UI、Web Dashboard、dataset capture、contact sheet、product showcase 和 YOLO front-main 检测展示。

必须注意：

- 摄像头不同于串口设备，通常没有稳定 by-id 串口路径。
- 左后/右后最终不能只靠 USB 拓展坞顺序判断。
- 当前工程默认 `/dev/video2` 为 `rear_left`，`/dev/video4` 为 `rear_right`。
- 如果实际画面方向反了，应修改上层 camera role mapping 或配置，不应改底层采集逻辑。
- 建议每次重接线后执行 final camera orientation check。

当前已知现象：

- 三摄已接入并可用于展示。
- 室内验证中曾观察到 FPS 偏低，约 front/left/right = 5/5/4 FPS。
- 退出阶段偶发 `ioctl(VIDIOC_QBUF): Bad file descriptor`，目前按摄像头释放阶段 warning 记录；主流程可 `main_flow_ok=True`。

## 2.3 YDLIDAR T-mini Plus LiDAR

设备：YDLIDAR T-mini Plus。

当前稳定 by-id：

`/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0`

baud：

`230400`

重新接线后实际可能映射到：

`/dev/ttyUSB0`

但代码和脚本必须优先使用 by-id，不应写死 `/dev/ttyUSB0` 作为唯一依据。

当前状态：

- LiDAR 单项测试已通过。
- RC8/RC9/RC12 链路中可展示 LiDAR packets / points / nearest / front / left / right / back。
- RC12 Web 和本地 UI 均提供 LiDAR radar panel、sector summary、nearest 点和 readiness 状态。

代表性能力：

- `packets > 0`
- `points > 0`
- `nearest_mm` 可用
- `front_mm` / `left_mm` / `right_mm` / `back_mm` 可用于展示
- LiDAR 近距 DANGER 可进入风险展示

重要边界：

- 室内出现 DANGER 多半来自近距离桌面、线缆、墙面、支架回波，不代表硬件错误。
- LiDAR 开阔地验证尚未完成。
- 不应把室内近距 DANGER 当作开阔地验证。
- 当前没有新增 LiDAR self-mask。
- 不修改 LiDAR 底层解析。

## 2.4 WHEELTEC H30 惯导模块

设备：WHEELTEC H30。

当前稳定 by-id：

`/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00`

baud：

`460800`

重新接线后实际可能映射到：

`/dev/ttyACM1`

但代码必须继续使用 by-id。

当前状态：

- H30 单项测试已通过。
- RC5 完成 H30 接入、显示、记录、shadow risk、fusion。
- RC8/RC9/RC12 中 H30 valid_rate、pitch、roll、yaw 可展示。
- 代表性结果包括 valid_rate 接近 1.0、accel_norm 接近 9.8、quat_norm 接近 1.0。

安装与标定：

- 当前安装存在 pitch offset，约 20 度左右。
- RC9 calibration dry-run 已记录建议偏移。
- RC9 calibration 属于显示/分析层 offset，不改变底层 raw sensor 数据，不改变 fusion 算法。

融合边界：

- H30 pitch/roll 可用于姿态风险。
- H30 yaw 只 display only，不参与融合。
- 不发送 H30 配置写命令。
- 不修改 H30 底层解析。

## 2.5 WHEELTEC G60 GNSS / GPS / 北斗模块

设备：WHEELTEC G60 GNSS。

当前稳定 by-id：

`/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00`

baud：

`9600`

重新接线后实际可能映射到：

`/dev/ttyACM0`

但代码必须继续使用 by-id。

当前室内状态：

- `G60_NO_FIX`
- `ANTENNA OK`
- `satellites=0`
- `fix_valid=False`

这属于室内正常状态，不算失败。

融合边界：

- G60 no-fix 不参与风险。
- G60 course display only，不参与安全决策。
- 室内 `G60_NO_FIX` 不应标为 FAIL。
- 外场 first fix 尚未验证。
- 不伪造 G60 fix。
- 不发送 G60 配置写命令。

## 2.6 AI 语音模块 / CH340 串口候选

当前 AI Voice USB candidate by-id：

`/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`

当前只允许 read-only probe。

USB 物理接入不等于协议确认。VisionGuard 从 RC9 到 RC12 一直坚持该边界：

- 可以枚举候选串口。
- 可以只读扫描多个 baud。
- 可以保存 ASCII / HEX preview。
- 可以统计 bytes / lines / possible frame headers。
- 不允许发送查询、初始化、播放、控制、告警相关命令。

RC10 / RC11 / RC12 中已实现 Voice Workbench / read-only bridge。

历史状态可能出现：

- 有时 `candidate_present=True`
- 有时 `candidate_present=False`
- 有时 `readable_baud=[230400]`
- 有时 `readable_baud=[]`

RC12 最新报告中的统一结论：

- `protocol_confirmed=False`
- `read_only=True`
- `commands_sent=False`
- `control_enabled=False`
- `alert_output_enabled=False`
- 最新 run 中 `candidate_present=False`
- 最新 run 中 `readable_baud=[]`

因此当前不能声称：

- 语音控制已完成。
- 语音播报已接入。
- 协议已确认。
- DK2500 已可向语音模块发送控制命令。

当前正确说法：

`Voice USB read-only workbench implemented; protocol not confirmed; no commands sent.`

## 2.7 STM32 告警硬件

用户说明 STM32 告警硬件可能已经单独做完或独立存在，但当前没有连接 DK2500。

当前软件状态：

- 不控制 STM32。
- 不提供 STM32 control API。
- 不触发真实 alert output。
- alerts 默认 OFF。
- UI/Web 中显示 `ALERTS OFF` 和 `STM32 NOT CONNECTED`。

不能声称：

- DK2500 到 STM32 告警闭环已完成。
- 真实振动/蜂鸣/LED 告警已由 VisionGuard 控制。
- alerts 已默认打开。

---

# 3. USB / 设备映射原则

当前项目经历过多轮重接线与硬件恢复验证，因此设备映射原则必须写清楚。

核心原则：

- 不能用拓展坞第几个口判断设备角色。
- 不能把 `/dev/ttyUSB0`、`/dev/ttyACM0` 写死为唯一设备路径。
- 串口类设备必须优先使用 `/dev/serial/by-id/`。
- 摄像头虽然当前使用 `/dev/video0/2/4`，但 rear_left / rear_right 必须通过实际画面确认。
- 每次重接线后建议执行 camera orientation check 和 USB topology check。

当前稳定映射表：

| 模块 | 工程角色 | 设备路径 | baud | 状态 |
| --- | --- | --- | --- | --- |
| Front Camera | `front_main` | `/dev/video0` | - | 已接入 |
| Rear Left Camera | `rear_left` | `/dev/video2` | - | 已接入，需画面确认 |
| Rear Right Camera | `rear_right` | `/dev/video4` | - | 已接入，需画面确认 |
| LiDAR | T-mini Plus | `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0` | `230400` | PASS |
| H30 | IMU / Pose | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00` | `460800` | PASS |
| G60 | GNSS | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00` | `9600` | 室内 `NO_FIX` 正常 |
| Voice USB | AI voice candidate | `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` | scan only | read-only / protocol unknown |

注意：

- LiDAR 重新接线后实际可能是 `/dev/ttyUSB0`，但应使用 by-id。
- H30 重新接线后实际可能是 `/dev/ttyACM1`，但应使用 by-id。
- G60 重新接线后实际可能是 `/dev/ttyACM0`，但应使用 by-id。
- Voice USB 重新接线后实际可能是 `/dev/ttyUSB1`，但应使用 by-id。

---

# 4. 软件总体架构

VisionGuard 是 Python 项目，运行在 `.venv` 虚拟环境中。当前代码结构包含底层传感器适配、异步 runtime、风险融合、数据记录、UI/Web 展示、readiness 管理、voice read-only workbench 和报告生成。

文字版架构图：

`Cameras / LiDAR / H30 / G60 / Voice USB`  
→ `Adapters / Parsers`  
→ `RC8 Async Runtime`  
→ `Perception / Risk / Fusion`  
→ `Recording / Dataset / Reports`  
→ `Product Console / Web Dashboard / Readiness / Voice Workbench`

主要软件层：

| 层级 | 内容 | 当前状态 |
| --- | --- | --- |
| 传感器输入 | 三摄、LiDAR、H30、G60、Voice USB candidate | 已接入/只读/显示 |
| 解析适配 | LiDAR serial、H30 YIS、G60 NMEA、camera capture、YOLO inference | 已实现 |
| Async Runtime | RC8 多 worker pipeline、snapshot、health | 已实现 |
| 风险融合 | LiDAR/base risk、H30 pose risk、G60 context、YOLO context | 已实现，规则保持不变 |
| 数据记录 | RC9 dataset capture、metadata、sensors、detections | 已实现 |
| 伪标注 | pseudo label review、labels_review.csv | 已实现，非真值 |
| YOLO export | YOLO 格式导出 scaffold | 已实现，非训练 |
| 本地 UI | RC7 到 RC12 Product Console | 已实现 |
| Web | RC10 到 RC12 dashboard、API、lite/fps mode | 已实现 |
| Readiness | field/dataset/annotation/training/eval matrix | 已实现 |
| Voice | read-only probe/workbench | 已实现，协议未知 |
| Reporting | RC9/RC11/RC12 status/showcase/final reports | 已实现 |

当前 RC12 Web API 使用缓存快照和低频轮询：

- 默认 polling：1000ms。
- frame refresh：默认 2 FPS。
- `?lite=1`：禁用摄像头帧拉取。
- `?fps=1`：降低 frame refresh。
- `/api/state` 返回 last known snapshot。
- Web 不应因为 camera/YOLO 卡住 API。

---

# 5. 核心代码模块说明

## 5.1 `src/visionguard/lidar/`

该目录包含 T-mini Plus LiDAR 相关框架。当前项目将 YDLIDAR T-mini Plus 作为主要距离感知雷达，支持：

- 串口读取。
- 点云/扫描 packet 解析。
- invalid point filtering。
- nearest distance。
- front / left / right / back sector summary。
- LiDAR radar view 和 UI/Web 展示。

当前状态：

- LiDAR by-id 接入已通过。
- packets / points 可用。
- nearest/front/left/right/back 可被 UI/Web/recording 使用。
- 室内 DANGER 不代表开阔地验证完成。

边界：

- 不修改 LiDAR 底层解析。
- 不新增 LiDAR self-mask。
- 不把室内回波当作 open-field validation。

## 5.2 `src/visionguard/imu/`

该目录包含 H30 / YIS parser、pose adapter 和姿态数据处理。H30 当前用于：

- pitch / roll / yaw 读取。
- valid_rate、accel_norm、quat_norm 等状态展示。
- pitch/roll 姿态风险上下文。
- Product Console / Web Dashboard 姿态仪展示。
- RC9 calibration display offset。

当前状态：

- H30 单项测试通过。
- valid_rate 接近 1.0。
- pitch offset 约 20 度左右，已通过 RC9 calibration dry-run 记录建议。

边界：

- yaw display only。
- yaw 不进入融合。
- 不发送 H30 配置写命令。
- calibration offset 是显示/分析层，不改 raw sensor。

## 5.3 `src/visionguard/gnss/`

该目录包含 G60 NMEA parser、fix watch、GNSS adapter 和状态输出。G60 当前用于：

- GNSS 状态读取。
- antenna status 展示。
- satellites / hdop / fix_valid 展示。
- 室内 no-fix 信息展示。
- Web GNSS waiting panel。

当前状态：

- 室内 `G60_NO_FIX` 正常。
- `ANTENNA OK`。
- satellites=0。
- fix_valid=False。

边界：

- no-fix no risk。
- course display only。
- 外场 first fix 未验证。
- 不伪造 fix。
- 不发送 G60 配置写命令。

## 5.4 `src/visionguard/fusion/`

该目录包含风险融合与空间感知相关逻辑。当前融合思想包括：

- LiDAR / base risk。
- H30 pitch/roll pose risk。
- G60 context。
- YOLO object perception context。
- risk sources。
- final risk。

必须明确：

- G60 no-fix 不参与风险。
- H30 yaw display only，不参与融合。
- G60 course display only，不参与安全决策。
- 当前任务没有修改 TTC/risk/alert 核心算法。
- RC12 只是展示、readiness、reporting 层增强。

## 5.5 `src/visionguard/runtime/`

该目录包含 RC8 async pipeline。RC8 是当前实时主链路的核心：

- camera worker。
- LiDAR worker。
- H30 worker。
- G60 worker。
- YOLO worker。
- UI loop。
- state snapshot。
- health fields。
- worker stale / last_error / reconnect / age / fps 等状态展示。

RC8 之后的 RC9 到 RC12 均在不破坏 RC8 主逻辑的前提下增强：

- 数据采集。
- 稳定性测试。
- 健康监控。
- Web state provider。
- Product Console。
- readiness 和 report。

## 5.6 `src/visionguard/ui/`

该目录包含本地 OpenCV UI 演进。

路线：

- RC7：多页面 Operator Console。
- RC8：Presentation UI。
- RC10：Product Console。
- RC10.1 到 RC10.5：多轮视觉优化。
- RC11：Final Consolidation Console。
- RC12：Multi-Layer Product Console。

RC12 Product Console 页面：

- `overview`
- `perception`
- `safety`
- `operations`
- `topology`
- `data_pipeline`
- `readiness`
- `ml_workflow`
- `voice_workbench`
- `truthfulness`
- `demo`
- `health`

输出：

- `reports/rc12/product_pages/`
- `reports/rc12/rc12_product_contact_sheet.png`

## 5.7 `src/visionguard/web/`

该目录包含 RC10 到 RC12 的 Web Dashboard。实现方式：

- Python 标准库 `http.server`。
- 静态 HTML/CSS/JS。
- 不使用 Flask/FastAPI。
- 不使用 npm/React/Vue/CDN。
- 不提供危险控制 API。
- 不提供 alert trigger API。
- 不提供 STM32 control API。
- 不提供 voice command send API。

RC12 API：

- `/api/state`
- `/api/health`
- `/api/readiness`
- `/api/voice`
- `/api/performance`
- `/api/frame/front`
- `/api/frame/rear_left`
- `/api/frame/rear_right`

RC12 Web performance：

- 1000ms polling。
- 2 FPS frame refresh。
- `?lite=1` 轻量模式。
- `?fps=1` 降低帧刷新。
- API snapshot cache。
- request throttling。
- offline banner。

Web preview：

- `reports/rc12/web_preview/index.html`
- `reports/rc12/web_preview/style.css`
- `reports/rc12/web_preview/app.js`

## 5.8 `src/visionguard/readiness/`

该目录管理第三点完整工程边界：

- field readiness。
- dataset readiness。
- annotation readiness。
- training readiness。
- evaluation readiness。
- readiness matrix。
- truthfulness flags。

RC12 当前输出：

- `reports/rc12/readiness_matrix.json`
- `reports/rc12/readiness_matrix.md`
- `reports/rc12/field_readiness.json`
- `reports/rc12/dataset_readiness.json`
- `reports/rc12/annotation_readiness.json`
- `reports/rc12/training_readiness.json`
- `reports/rc12/eval_readiness.json`
- `reports/rc12/truthfulness_flags.json`

## 5.9 `src/visionguard/voice/`

该目录包含 voice probe、notifier 抽象和 RC12 voice workbench。

当前只允许：

- USB candidate 枚举。
- by-id path 检查。
- read-only baud scan。
- raw preview 保存。
- readable baud history。
- protocol readiness 状态。
- UI/Web/API/report 展示。

当前禁止：

- 发送播放命令。
- 发送初始化命令。
- 发送查询命令。
- 接入 alerts。
- 声称 voice control ready。

## 5.10 `src/visionguard/reporting/`

该目录包含报告构建器：

- RC9 status report。
- RC10/RC11 final report。
- RC12 showcase report。
- truthfulness report。

RC12 当前报告：

- `reports/rc12/rc12_showcase_report.md`
- `reports/rc12/rc12_showcase_report.json`

报告包含：

- 当前可展示能力。
- Web dashboard 能力。
- Product console 能力。
- 第三点 readiness 状态。
- 第四点 voice workbench 状态。
- performance / lite mode。
- no fake validation / no fake training / no voice commands。

---

# 6. 版本路线：RC5 到 RC12

## RC5

RC5 完成 H30 pose 接入、显示、记录、shadow risk 和 fusion 相关能力。

核心成果：

- H30 pitch/roll/yaw 数据读取。
- H30 UI 展示。
- H30 record。
- H30 shadow risk。
- H30 fusion context。
- yaw display only。

边界：

- yaw 不参与融合。
- 不发送 H30 配置写命令。

## RC6

RC6 完成 H30 + G60 多传感器融合框架。

核心成果：

- G60 GNSS 接入。
- H30 + G60 状态融合展示。
- G60 no-fix no-risk。
- course display only。
- 室内 G60_NO_FIX 不算失败。

## RC7

RC7 完成本地多页面 Operator Console。

页面包括：

- overview。
- cameras。
- lidar。
- h30。
- g60。
- fusion。
- recording。
- health。

RC7.1 到 RC7.3A 继续完成：

- headless screenshot export。
- Visual Polish。
- Visual QA Fix。
- Clean Contact Sheet。

## RC8

RC8 完成异步实时主链路和 YOLO real/NPU。

核心成果：

- Async live pipeline。
- Three-camera worker。
- LiDAR worker。
- H30 worker。
- G60 worker。
- YOLO real/OpenVINO/NPU worker。
- Presentation UI。
- headless performance benchmark。
- 三摄 + LiDAR + H30 + G60 + YOLO NPU 全链路恢复。

代表性状态：

- `main_flow_ok=True`
- `YOLO_REAL_AVAILABLE=True`
- `yolo_device=NPU`
- `h30_valid_rate=1.00`
- `g60_status=G60_NO_FIX`
- `ALERTS_OFF=True`

## RC9

RC9 是 Indoor Completion Pack。

核心成果：

- calibration assistant。
- dataset capture。
- pseudo label review。
- YOLO export scaffold。
- stability test。
- health watchdog。
- voice probe。
- status report。
- one-click indoor complete check。

验证结果：

- `RC9_INDOOR_COMPLETE_PASS`

边界：

- calibration 是显示/分析层。
- dataset capture 保存的是数据，不是 ground truth。
- pseudo labels 不能当真实标注。
- YOLO export 不代表已训练模型。
- custom model trained = NO。
- mAP/precision/recall = NOT VERIFIED。

## RC10

RC10 是 Product UI + Web Dashboard + Demo/ML/Voice Scaffold。

核心成果：

- 本地 Product Console。
- Web Dashboard。
- Demo mode。
- Synthetic demo dataset。
- ML scaffold check。
- Voice read-only bridge。
- one-click full indoor demo。

验证结果：

- `RC10_FULL_INDOOR_DEMO_PASS`

## RC10.1 ~ RC10.5

RC10.1 到 RC10.5 是多轮 UI/Web 视觉优化和展示验收。

核心成果：

- 去除棕色旧工控风。
- Product Console 多页截图。
- Web preview 修复。
- Web Dashboard API 验证。
- readiness / voice 状态展示。
- contact sheet。
- Final Visual Polish。

边界：

- 这些版本主要是 UI/Web polish。
- 未修改底层算法。
- 未新增真实外场验证。

## RC11

RC11 是 Final Consolidation Pack。

核心成果：

- 本地 UI 最终整合。
- Web Dashboard 最终整合。
- Field/Dataset/Annotation/Training/Eval readiness 独立化。
- Voice read-only probe 完整安全闭环。
- Web lite/fps mode。
- Final report。

验证结果：

- `RC11_FULL_FINAL_SHOWCASE_PASS`

## RC12

RC12 是 Multi-Layer Product Experience Pack。

核心成果：

- Command Center / Overview。
- Perception Layer。
- Safety / Fusion Layer。
- Operations Layer。
- Sensor Topology。
- Data Pipeline。
- Field / Dataset / ML Readiness。
- Annotation / Training / Evaluation Workflow。
- Voice Workbench。
- Truthfulness / Claims。
- Demo。
- Health。

Web performance：

- 1000ms polling。
- 2 FPS frame refresh。
- `?lite=1`。
- `?fps=1`。
- API snapshot cache。

验证结果：

- `RC12_VISUAL_ACCEPTANCE_PASS`
- `RC12_FULL_SHOWCASE_PASS`

---

# 7. 当前验证结果总表

| 项目 | 当前状态 | 说明 |
| --- | --- | --- |
| 三摄接入 | PASS | `/dev/video0/2/4` |
| LiDAR 单项 | PASS | packets/points 正常 |
| H30 单项 | PASS | valid_rate 约 1 |
| G60 单项 | PASS/INFO | 室内 `NO_FIX` 正常 |
| YOLO NPU | PASS | `YOLO_REAL_AVAILABLE=True`，device=NPU |
| RC8 live | PASS | `main_flow_ok=True` |
| RC9 indoor | PASS | `RC9_INDOOR_COMPLETE_PASS` |
| RC10 web/ui | PASS | Product UI + Web |
| RC11 final | PASS | Final consolidation |
| RC12 showcase | PASS | Multi-layer product experience |
| 外场 G60 fix | NOT VERIFIED | 未做外场 |
| LiDAR 开阔地 | NOT VERIFIED | 未做开阔地 |
| 人工标注 | NO | `accepted_labels_count=0` |
| Custom YOLO training | NO | no ground truth |
| mAP/precision/recall | NOT VERIFIED | no GT |
| Voice protocol | UNKNOWN | read-only only |
| STM32 DK2500 control | NOT CONNECTED | no control |
| alerts | OFF | default off |

RC12 readiness matrix 代表性状态：

| Readiness 模块 | 当前状态 | 说明 |
| --- | --- | --- |
| Field | `NOT_VERIFIED` | 外场 G60 / LiDAR 未真实验证 |
| Dataset | `READINESS_ONLY` | 有 session / demo session，但不能等同外场验证 |
| Annotation | `NO_ACCEPTED_HUMAN_LABELS` | accepted labels = 0 |
| Training | `NO_GROUND_TRUTH` | custom model trained = False |
| Evaluation | `NO_GROUND_TRUTH` | mAP/precision/recall 不可用 |
| Voice | `READ_ONLY` | protocol unknown / commands_sent=False |

---

# 8. 当前 UI / Web 展示能力

## 8.1 本地 Product Console

RC12 Product Console 是当前本地 OpenCV 展示层。它的目标不是调试窗口，而是适合演示、答辩、方案展示和系统验收的多层 Product Console。

启动脚本：

```bash
bash scripts/run_rc12_product_console.sh
```

截图导出：

```bash
bash scripts/run_rc12_visual_acceptance.sh
```

RC12 页面：

- `overview`
- `perception`
- `safety`
- `operations`
- `topology`
- `data_pipeline`
- `readiness`
- `ml_workflow`
- `voice_workbench`
- `truthfulness`
- `demo`
- `health`

输出文件：

- `reports/rc12/product_pages/overview.png`
- `reports/rc12/product_pages/perception.png`
- `reports/rc12/product_pages/safety.png`
- `reports/rc12/product_pages/operations.png`
- `reports/rc12/product_pages/topology.png`
- `reports/rc12/product_pages/data_pipeline.png`
- `reports/rc12/product_pages/readiness.png`
- `reports/rc12/product_pages/ml_workflow.png`
- `reports/rc12/product_pages/voice_workbench.png`
- `reports/rc12/product_pages/truthfulness.png`
- `reports/rc12/product_pages/demo.png`
- `reports/rc12/product_pages/health.png`
- `reports/rc12/rc12_product_contact_sheet.png`

本地 UI 显示重点：

- FINAL RISK。
- BASE RISK。
- Cameras。
- LiDAR radar。
- H30 attitude。
- G60 waiting panel。
- YOLO runtime。
- System health。
- Operations timeline。
- Sensor topology。
- Data pipeline。
- Readiness matrix。
- Voice workbench。
- Truthfulness claims。

## 8.2 Web Dashboard

RC12 Web Dashboard 使用 Python 标准库 `http.server` 和静态 HTML/CSS/JS 实现。

启动脚本：

```bash
bash scripts/run_rc12_web_dashboard.sh
```

访问地址：

```text
http://127.0.0.1:8016
```

远程访问可使用：

```text
http://<DK2500_IP>:8016
```

轻量模式：

```text
http://127.0.0.1:8016/?lite=1&fps=1
```

Web API：

- `/api/state`
- `/api/health`
- `/api/readiness`
- `/api/voice`
- `/api/performance`
- `/api/frame/front`
- `/api/frame/rear_left`
- `/api/frame/rear_right`

API preview 输出：

- `reports/rc12/api_state_preview.json`
- `reports/rc12/api_health_preview.json`
- `reports/rc12/api_readiness_preview.json`
- `reports/rc12/api_voice_preview.json`
- `reports/rc12/api_performance_preview.json`

Web preview：

- `reports/rc12/web_preview/index.html`
- `reports/rc12/web_preview/style.css`
- `reports/rc12/web_preview/app.js`

如果打开 `index.html` 看到 HTML 源码，通常说明用文本编辑器打开了文件。应使用浏览器打开，或启动 Web server 后访问 URL。

---

# 9. 第三点完整说明：Field / Dataset / Annotation / Training / Eval Readiness

用户当前不做外场、不做人工标注、不做专用训练、不做 mAP 评估。因此 VisionGuard 不能通过 demo/scaffold/pseudo label 伪造这些真实结果。RC12 的处理方式是把这些能力做成完整工程入口、workflow、readiness matrix 和 report，但真实状态保持未验证。

## 9.1 Field readiness

当前 RC12 代表性状态：

- `outdoor_g60_first_fix_verified=False`
- `outdoor_lidar_open_field_verified=False`
- `status=NOT_VERIFIED`
- `latest_g60_status=G60_NO_FIX_OR_UNKNOWN_INDOOR`
- `has_real_lat_lon=False`
- `has_outdoor_marker=False`

说明：

- 室内 `G60_NO_FIX` 正常。
- 必须到室外开阔天空才能验证 G60 first fix。
- LiDAR 开阔地验证需要真实 open-field log/session。
- demo data 不算 outdoor validation。
- field readiness 的 NOT_VERIFIED 不是软件失败，而是真实测试尚未执行。

## 9.2 Dataset readiness

当前 RC12 代表性状态：

- `real_dataset_sessions_count=4`
- `demo_dataset_sessions_count=6`
- `sessions_with_frames=4`
- `sessions_with_detections=4`
- `labels_review_files_count=2`
- `pseudo_labels_available=True`
- `manual_ground_truth_available=False`
- `accepted_labels_count=0`
- `reviewer_count=0`
- `status=READINESS_ONLY`

说明：

- `datasets/visionguard/sessions/` 中存在真实/室内 session。
- `datasets/visionguard/demo_sessions/` 中存在 demo/synthetic session。
- demo_sessions 不等于真实外场数据。
- detections 和 pseudo labels 不等于人工真值。
- labels_review.csv 只是复核入口；没有 accepted human labels 时不能称为 ground truth。

## 9.3 Annotation readiness

当前 RC12 状态：

- `annotation_ready=False`
- `manual_ground_truth=False`
- `accepted_labels_count=0`
- `reviewer_count=0`
- `reason=NO_ACCEPTED_HUMAN_LABELS`

说明：

- 当前没有人工 accepted labels。
- pseudo labels 仍然是 pseudo。
- auto-accepted 也不能等同人工真值。
- 后续需要人工标注或人工复核 accepted labels。

## 9.4 Training readiness

当前 RC12 状态：

- `TRAINING_READY=False`
- `custom_model_trained=False`
- `has_ground_truth=False`
- `has_train_val_split=False`
- `pseudo_only=True`
- `reason=NO_GROUND_TRUTH`

说明：

- 当前可以生成训练计划或数据导出 scaffold。
- 不能训练并声称得到专用模型。
- 不能声称 custom model trained = YES。
- 后续必须先完成人工真值标注和 train/val split。

## 9.5 Eval readiness

当前 RC12 状态：

- `MAP_AVAILABLE=False`
- `precision_recall_available=False`
- `has_predictions=False`
- `has_ground_truth=False`
- `has_eval_report=False`
- `reason=NO_GROUND_TRUTH`

说明：

- 没有 ground truth，就不能计算可信 mAP。
- 没有 eval split 和 predictions，就不能计算 precision/recall。
- 当前 Web/UI/report 只能显示 `NOT VERIFIED`。

## 9.6 Truthfulness policy

当前 truthfulness flags：

- `outdoor_g60_first_fix_verified=False`
- `outdoor_lidar_open_field_verified=False`
- `manual_ground_truth=False`
- `pseudo_labels_only=True`
- `annotation_ready=False`
- `training_ready=False`
- `custom_model_trained=False`
- `map_verified=False`
- `precision_recall_verified=False`
- `stm32_connected_to_dk2500=False`
- `voice_protocol_confirmed=False`
- `voice_commands_sent=False`
- `alerts_default_off=True`

可以展示：

- readiness matrix。
- demo scenes。
- dataset sessions。
- pseudo labels。
- labels review workflow。
- training/eval scaffold。
- Web/Product UI。

不能声称：

- 外场 G60 已 first fix。
- LiDAR 开阔地已验证。
- 有人工真值数据集。
- 专用 YOLO 已训练完成。
- mAP/precision/recall 已验证。
- voice protocol 已确认。

---

# 10. 第四点完整说明：AI Voice USB Read-only Workbench

AI 语音模块当前通过 USB 候选串口进入 VisionGuard 的安全接入管理，但协议尚未确认。

候选 by-id：

`/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`

USB 物理接入与协议确认不同：

- 物理接入只能说明系统可能看到一个 USB serial candidate。
- readable baud 只能说明某个波特率下可能读到字节。
- 协议确认需要明确帧格式、命令格式、初始化流程、播放/控制协议和安全测试。
- 在协议未知时，不允许发送任何字节。

RC12 Voice Workbench 当前代表性状态：

- `candidate_present=False` in latest run。
- earlier runs may have present/readable baud。
- `readable_baud=[]` in latest run。
- `protocol_confirmed=False`
- `read_only=True`
- `commands_sent=False`
- `control_enabled=False`
- `alert_output_enabled=False`
- `status=USB_CANDIDATE_NOT_FOUND` in latest run。

当前不能做：

- 语音播报。
- 语音控制。
- 告警输出。
- 串口写命令。
- 查询命令。
- 初始化命令。
- 播放命令。

未来真正接入需要：

- 协议文档。
- 已知帧格式。
- 明确初始化/播放命令。
- 只读探测到稳定协议标识。
- 单项安全测试。
- 与 alerts/STM32 分离验证。
- 再由用户明确允许接入控制。

当前正确说法：

`Voice USB read-only workbench implemented; protocol not confirmed; no commands sent.`

---

# 11. 常用运行命令

所有命令默认在项目目录执行：

```bash
cd /home/su/桌面/visionguard
```

## 11.1 RC8 live YOLO real

示例命令：

```bash
.venv/bin/python scripts/visionguard_rc8_live_console.py \
  --headless \
  --seconds 20 \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8
```

用途：

- 验证 RC8 async runtime。
- 验证三摄、LiDAR、H30、G60、YOLO real 总链路。
- alerts 保持 OFF。

## 11.2 RC9 stability

示例命令：

```bash
.venv/bin/python scripts/visionguard_rc9_stability_test.py \
  --seconds 60 \
  --headless \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --profile-latency
```

用途：

- 室内稳定性检查。
- 记录 camera fps、LiDAR packets/points、H30 valid_rate、G60 status、YOLO fps/latency。
- G60_NO_FIX 室内作为 INFO。

## 11.3 RC12 Product Console

启动本地 Product Console：

```bash
bash scripts/run_rc12_product_console.sh
```

生成 Product Console 多页截图：

```bash
bash scripts/run_rc12_visual_acceptance.sh
```

输出：

- `reports/rc12/product_pages/`
- `reports/rc12/rc12_product_contact_sheet.png`

## 11.4 RC12 Web Dashboard

启动：

```bash
bash scripts/run_rc12_web_dashboard.sh
```

访问：

```text
http://127.0.0.1:8016
```

轻量模式：

```text
http://127.0.0.1:8016/?lite=1&fps=1
```

API 检查：

```bash
curl -s http://127.0.0.1:8016/api/state
curl -s http://127.0.0.1:8016/api/health
curl -s http://127.0.0.1:8016/api/readiness
curl -s http://127.0.0.1:8016/api/voice
curl -s http://127.0.0.1:8016/api/performance
```

## 11.5 RC12 Full Showcase

一键完整展示：

```bash
bash scripts/run_rc12_full_showcase.sh
```

当前验证结果：

- `RC12_VISUAL_ACCEPTANCE_PASS`
- `RC12_FULL_SHOWCASE_PASS`

## 11.6 Camera orientation check

建议在重接线后执行摄像头方向确认：

```bash
.venv/bin/python scripts/test_camera.py --camera front_main --real --frames 30
.venv/bin/python scripts/test_camera.py --camera rear_left --real --frames 30
.venv/bin/python scripts/test_camera.py --camera rear_right --real --frames 30
```

检查目标：

- `/dev/video0` 是否为 front_main。
- `/dev/video2` 是否为 rear_left。
- `/dev/video4` 是否为 rear_right。
- 若左右后反了，应改上层映射或配置说明，不改底层 camera adapter。

---

# 12. 当前已知问题与限制

1. 摄像头 FPS 偏低，front/left/right 约 5/5/4 FPS。
2. 偶发 `VIDIOC_QBUF Bad file descriptor` 出现在退出释放阶段，不是主流程失败。
3. G60 室内 `NO_FIX` 正常，但外场 first fix 未验证。
4. LiDAR 室内 DANGER 多由近距离桌面、墙面、线缆或支架回波导致。
5. LiDAR 开阔地验证尚未完成。
6. Voice USB candidate 状态不稳定，有时 present，有时 false。
7. Voice USB 历史上可能出现 readable baud，但协议仍未确认。
8. Voice protocol 未确认。
9. 当前 no manual ground truth。
10. 当前 accepted labels count = 0。
11. 当前 no custom model trained。
12. 当前 no mAP。
13. 当前 no precision/recall。
14. STM32 未接入 DK2500。
15. alerts OFF。
16. Web 使用标准库 http.server，适合本地/局域网展示，不是生产级后端框架。
17. UI/Web 已多轮优化，但最终视觉仍可按展示需求继续微调。
18. demo data 只能用于展示，不能作为外场验证。
19. pseudo labels 只能作为复核入口，不能作为人工真值。
20. readiness NOT_VERIFIED 不是程序失败，而是真实验证尚未执行。

---

# 13. 对外表述建议

## 可以说

- 基于 Intel DK-2500 的室内多传感器智能巡检原型已完成。
- 三摄、LiDAR、H30、G60、YOLO NPU 已接入到展示与状态链路。
- 室内主链路已通过多轮验证。
- RC9 Indoor Completion Pack 已通过。
- RC10/RC11/RC12 Product Console 和 Web Dashboard 已完成。
- 已具备 dataset capture / pseudo label review / YOLO export scaffold。
- 已具备 Field/Dataset/Annotation/Training/Eval readiness 管理系统。
- 已具备 AI Voice USB read-only workbench。
- 已具备 demo/showcase/report 能力。
- 系统保留 truthfulness flags，不伪造真实外场、标注、训练和评估。

## 不能说

- 不能说外场 G60 已定位成功。
- 不能说 LiDAR 开阔地已验证。
- 不能说已有人工标注数据集。
- 不能说训练了专用 YOLO。
- 不能说 custom model trained = YES。
- 不能说 mAP/precision/recall 已验证。
- 不能说语音协议已确认并可控制。
- 不能说语音播报已接入。
- 不能说 STM32 告警已经接入 DK2500。
- 不能说 alerts 已默认打开。
- 不能把 demo data 写成真实外场数据。
- 不能把 pseudo labels 写成人工 ground truth。

---

# 14. 最终结论

当前 VisionGuard 已完成“室内可验证、可展示、可记录、可追溯”的 Intel DK-2500 多传感器巡检平台原型。其核心价值在于多源感知接入、异步实时处理、OpenVINO/NPU 推理、风险融合、产品级 UI/Web 展示以及真实边界清晰的 readiness 管理。

从工程角度看，RC12 已经形成一个完整的室内产品化展示包：

- 有实时主链路。
- 有本地 Product Console。
- 有 Web Dashboard。
- 有多层业务页面。
- 有 sensor topology。
- 有 event timeline。
- 有 data pipeline。
- 有 readiness matrix。
- 有 voice workbench。
- 有 showcase report。
- 有 truthfulness flags。

从真实性角度看，系统也明确保留未完成边界：

- 外场 GNSS first fix 未验证。
- LiDAR 开阔地未验证。
- 人工标注未完成。
- 专用模型未训练。
- mAP/precision/recall 未验证。
- AI 语音协议未确认。
- STM32 告警闭环未接入。

后续若要进入真实部署阶段，必须补齐：

- 室外 G60 first fix。
- LiDAR 开阔地测试。
- 真实数据采集。
- 人工标注。
- 专用模型训练。
- mAP/precision/recall 评估。
- 语音模块协议确认。
- STM32 告警硬件接入与安全测试。

---

# 15. 验证文档生成

生成后可执行：

```bash
cd /home/su/桌面/visionguard
test -f docs/current_intel_dk2500_visionguard_full_system.md && echo DOC_CREATED
wc -l docs/current_intel_dk2500_visionguard_full_system.md
```

当前文档应满足：

- 至少 300 行。
- 中文为主。
- 包含硬件表。
- 包含软件架构。
- 包含 RC5 到 RC12 路线。
- 包含验证状态表。
- 包含第三点 readiness。
- 包含第四点 voice workbench。
- 包含不能对外声称的内容。
- 不修改 Python 源码。
- 不修改 sensor adapter。
- 不修改 UI/Web 代码。
- 不修改融合算法。
- 不修改硬件映射。

