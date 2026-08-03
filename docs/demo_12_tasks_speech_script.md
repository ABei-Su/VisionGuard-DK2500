# VisionGuard 12 项功能演示讲解词

> 只读整理说明：本文件基于当前工程中已经存在的脚本、配置、报告和页面入口整理，用于比赛现场演示与答辩准备。本次未运行 Product Console、未打开摄像头、未占用 LiDAR/H30/G60/AI Voice 串口，也未修改主程序源码。

> 相机映射提示：当前工程 `configs/helmet_mount_calibration.json` 记录的头盔演示绑定为 `front_main=/dev/video4`、`rear_left=/dev/video0`、`rear_right=/dev/video2`，且 `rear_left.flip_horizontal=True`。如果现场说明或旧文档写成其他顺序，请以演示前 `device_probe` 和 Product Console 启动输出为准，不在答辩现场临时改底层映射。

# 现场演示总流程

1. 开场 20 秒：说明系统组成。
2. 第 1-2 项：启动自检 + 三摄画面，预计 60 秒。
3. 第 3-4 项：LiDAR 距离 + 近距风险，预计 60 秒。
4. 第 5-6 项：H30 姿态 + G60 no-fix，预计 60 秒。
5. 第 7-8 项：YOLO/NPU + 多源融合风险，预计 90 秒。
6. 第 9-10 项：Product Console + Web Dashboard，预计 90 秒。
7. 第 11 项：数据记录/伪标注/YOLO export 入口，预计 60 秒。
8. 第 12 项：Readiness / Truthfulness 边界，预计 60 秒。
9. 结束 20 秒：总结系统工程完整性和真实性边界。

## 分任务 20-40 秒讲解词

### 任务 1：系统整体启动与硬件状态自检
各位评委，现在展示 VisionGuard 在 Intel DK-2500 上的整体启动与自检流程。系统先确认运行环境、USB 视频设备、串口 by-id 和 OpenVINO 推理环境，再进入 Product Console 总览页，用一个界面汇总多源传感、AI 推理、风险表达和健康状态。

### 任务 2：三路 USB 摄像头多方向画面采集与显示
这一页展示三路 USB 摄像头的多方向视觉感知。前向主摄承担目标检测输入，左右后向摄像头补充侧后方观察。界面同时显示帧率、帧年龄和状态，因此可以判断画面是否实时刷新。

### 任务 3：YDLIDAR T-mini Plus 激光雷达距离感知演示
这一部分展示 T-mini Plus 激光雷达的室内距离感知。系统读取真实点云和回波，计算最近距离、扇区覆盖和聚类信息；桌面、线缆和墙面的近距回波也会如实呈现。

### 任务 4：近距离障碍物风险状态提示演示
这里展示从感知到风险表达的闭环。系统把 LiDAR 最近距离、视觉检测、模块在线状态和策略约束汇总成统一风险等级；硬件告警输出采用手动 arm 策略，现场默认展示软件告警和 UI 告警。

### 任务 5：WHEELTEC H30 姿态数据读取与姿态状态显示
这一页展示 WHEELTEC H30 惯导的只读姿态数据。系统读取 pitch、roll、yaw，并显示零点校准状态；当前 yaw 只作为显示信息，不参与核心风险融合。

### 任务 6：WHEELTEC G60 GNSS 实时定位 / 室内 no-fix / 外场日志回放演示
这一页展示 WHEELTEC G60 的 GNSS 接入。系统实时读取 NMEA0183 数据，解析 GGA、RMC、GSA、GSV、VTG 等语句。当室外或窗边获得有效 fix 时，界面显示经纬度、卫星数、高度、速度、航向和本地轨迹；如果在室内没有 fix，系统不会伪造坐标，而是明确显示 G60_NO_FIX，并且不参与风险计算。为了保证现场演示稳定，我们也支持回放外场真实采集的 G60 日志，页面会明确标注 replay，不把它说成实时定位。

### 任务 7：YOLO / OpenVINO / Intel NPU 端侧目标检测演示
这一项展示 Intel 端侧 AI 推理能力。系统用 YOLO 与 OpenVINO 完成目标检测，将 person 显示为“人员”，将 car、bus、truck、motorcycle、bicycle 聚合为“车辆”。所有框和置信度来自真实推理输出；车辆 demo 图片会明确标注为离线识别。

### 任务 8：多源感知状态融合与风险等级表达演示
这一页展示 VisionGuard 的多源融合逻辑。三路摄像头、LiDAR、H30、G60 和 YOLO 汇入统一状态模型，再形成风险等级和原因，同时保留 no-fix、display only、software only 等边界。

### 任务 9：本地 Product Console 多页面可视化展示
Product Console 是本项目的本地产品化展示界面。它把传感器、AI 推理、风险、Web、就绪度和真实性边界组织成多个中文页面，适合比赛现场快速切换。

### 任务 10：Web Dashboard 局域网状态展示
Web Dashboard 用于把 DK2500 的本地状态发布到局域网，便于 Windows 端或手机查看。它和 Product Console 共用状态模型，但 Web 不允许远程打开硬件告警输出。

### 任务 11：数据记录、伪标注复核与 YOLO 导出流程入口演示
这一项展示数据闭环入口。系统可以记录现场感知数据，并基于模型输出生成伪标签，后续进入人工复核和 YOLO 格式导出；伪标签不是人工真值，导出数据集也不等于完成训练。

### 任务 12：Readiness Matrix 与 Truthfulness Flags 真实性边界展示
最后展示 Readiness Matrix 和 Truthfulness Flags。Readiness 说明系统工程完成度，Truthfulness 说明我们没有把未完成验证写成已完成。

## 5-8 分钟总讲解稿

各位评委好，我们展示的是 VisionGuard，一套基于 Intel DK-2500 的多传感器城市设施智能巡检与安全预警系统。系统由三路 USB 摄像头、YDLIDAR T-mini Plus、WHEELTEC H30、WHEELTEC G60、YOLO/OpenVINO 推理、本地 Product Console、Web Dashboard 和数据记录流程组成。

首先进行整体启动与自检，确认 Python、OpenVINO、USB 视频设备、串口 by-id 和设备探测结果，再进入 Product Console 总览页。随后展示三路摄像头、LiDAR 点云和近距风险，让评委看到多方向画面、最近距离、扇区状态和风险等级变化。

接着展示 H30 和 G60。H30 以只读方式显示 pitch、roll、yaw；G60 以只读 NMEA 方式接入，室内 no-fix 是正常状态，系统不伪造经纬度，不让 no-fix 参与风险计算；若有外场真实日志，可用 replay 明确标注回放。然后展示 YOLO/OpenVINO/NPU 推理，人员进入主摄画面时显示真实检测框、中文类别、置信度和位置描述；车辆 demo 图片会明确标注为离线识别。

后半段展示多源融合、Product Console 多页面和 Web Dashboard。Web 端提供 state、health、readiness、performance、frame、risk 等接口，但不远程打开硬件告警输出。第十一项展示数据记录、伪标注复核和 YOLO 导出入口，同时说明 pseudo labels 不是人工真值，YOLO export 不是训练完成。

最后用 Readiness Matrix 和 Truthfulness Flags 收尾，说明系统哪些能力已经接入，哪些内容不能夸大：没有声称外场 G60 first fix，没有声称 LiDAR 开阔地专项验证完成，没有正式 mAP/precision/recall，没有 AI Voice 控制闭环，也没有把 Nano/Arduino 写成 DK2500 已闭环控制。
