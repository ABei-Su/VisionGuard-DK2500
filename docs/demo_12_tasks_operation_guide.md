# VisionGuard 12 项功能演示操作手册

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

# 演示前准备命令清单

```bash
cd /home/su/桌面/visionguard
pwd
test -x .venv/bin/python && .venv/bin/python --version
source .venv/bin/activate
.venv/bin/python scripts/check_openvino_env.py
.venv/bin/python scripts/probe_openvino_devices.py || true
ls -l /dev/video* 2>/dev/null || true
ls -l /dev/serial/by-id 2>/dev/null || true
.venv/bin/python scripts/list_cameras.py --max-index 8
.venv/bin/python scripts/check_usb_topology.py
.venv/bin/python scripts/check_uart_devices.py
.venv/bin/python scripts/visionguard_rc12_device_probe.py --print-json
ss -ltnp | grep 8016 || true
mkdir -p logs reports reports/demo_12_tasks_screenshots
hostname -I
.venv/bin/python scripts/run_all_mock.py
.venv/bin/python scripts/visionguard_rc12_readiness_matrix.py
.venv/bin/python scripts/visionguard_rc12_intel_closed_loop_check.py --seconds 30 || true
./scripts/run_rc12_helmet_product_console.sh --lang zh --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
.venv/bin/python scripts/visionguard_rc9_dataset_capture.py --seconds 20 --fps 5 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --enable-yolo --yolo-mode real --yolo-device NPU --prefer-int8 --session-name demo_session_$(date +%Y%m%d_%H%M%S)
cat reports/rc12/readiness_matrix.md 2>/dev/null || true
cat reports/rc12/truthfulness_flags.md 2>/dev/null || true
```

## 任务 1：系统整体启动与硬件状态自检

### 1. 演示目标
向评委展示 DK2500 工程目录、虚拟环境、OpenVINO 运行环境、USB/串口/视频节点和系统健康入口。重点说明系统不是单一模型演示，而是多传感器、端侧 AI、UI/Web 和报告链路组成的工程系统。

### 2. 推荐演示入口
终端命令 + 已生成报告/日志文件 + Product Console `overview` 页面。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
pwd
.venv/bin/python --version
.venv/bin/python scripts/check_openvino_env.py
.venv/bin/python scripts/visionguard_rc12_device_probe.py --print-json
./scripts/run_rc12_helmet_product_console.sh --lang zh --page overview --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
终端显示 Python/OpenVINO/设备探测结果；Product Console 总览页显示三摄、LiDAR、H30、G60、YOLO、alerts、Web 等模块状态。

### 7. 现场讲解词
各位评委，现在展示 VisionGuard 在 Intel DK-2500 上的整体启动与自检流程。系统先确认运行环境、USB 视频设备、串口 by-id 和 OpenVINO 推理环境，再进入 Product Console 总览页，用一个界面汇总多源传感、AI 推理、风险表达和健康状态。

### 8. 截图建议
Product Console `overview` 页面和终端 `device_probe` 输出。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 2：三路 USB 摄像头多方向画面采集与显示

### 1. 演示目标
展示头盔前向、左后、右后三路 USB 摄像头的同步画面、绑定关系、FPS、帧年龄和 live/stale 状态。

### 2. 推荐演示入口
Product Console `cameras` 页面；备用入口 `scripts/list_cameras.py`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/video* 2>/dev/null || true
.venv/bin/python scripts/list_cameras.py --max-index 8
./scripts/run_rc12_helmet_product_console.sh --lang zh --page cameras --display-scale 0.85 --mode live --enable-cameras --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
三路画面同屏展示，主摄用于前向 YOLO 叠加，左右后向摄像头用于侧后方向观察；界面显示设备路径、FPS、frame age 和 live/stale 状态。

### 7. 现场讲解词
这一页展示三路 USB 摄像头的多方向视觉感知。前向主摄承担目标检测输入，左右后向摄像头补充侧后方观察。界面同时显示帧率、帧年龄和状态，因此可以判断画面是否实时刷新。

### 8. 截图建议
Product Console `cameras` 页面。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 3：YDLIDAR T-mini Plus 激光雷达距离感知演示

### 1. 演示目标
展示 LiDAR 的 360 度点云、最近距离、扇区状态和回波/cluster 信息，说明室内近距回波真实显示。

### 2. 推荐演示入口
Product Console `lidar` 页面；备用脚本 `test_tmini_plus_lidar.py`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/serial/by-id 2>/dev/null || true
./scripts/run_rc12_helmet_product_console.sh --lang zh --page lidar --display-scale 0.85 --mode live --enable-lidar
.venv/bin/python scripts/test_tmini_plus_lidar.py --mode mock --frames 10
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
LiDAR 页面出现 360 度点云、nearest、sector 状态、clusters/returns 计数；障碍物靠近时 nearest 变小。

### 7. 现场讲解词
这一部分展示 T-mini Plus 激光雷达的室内距离感知。系统读取真实点云和回波，计算最近距离、扇区覆盖和聚类信息；桌面、线缆和墙面的近距回波也会如实呈现。

### 8. 截图建议
Product Console `lidar` 页面。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 4：近距离障碍物风险状态提示演示

### 1. 演示目标
展示障碍进入感知范围后，系统如何从 LiDAR nearest、视觉目标和状态融合中表达 OK/WARNING/DANGER 风险。

### 2. 推荐演示入口
Product Console `overview`/`lidar`/`topology`；Web `/api/risk`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page overview --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8
curl http://127.0.0.1:8016/api/risk
```

### 5. Web / UI 打开方式
本地 Web 后端启动：
```bash
cd /home/su/桌面/visionguard
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
本机访问 `http://127.0.0.1:8016/`；局域网访问前运行 `hostname -I`，再访问 `http://<DK2500_IP>:8016/`。可复核 API：`/api/state`、`/api/health`、`/api/readiness`、`/api/performance`、`/api/frame/front_main`、`/api/yolo`、`/api/risk`、`/api/truthfulness`、`/api/voice`。

### 6. 评委应看到的现象
障碍靠近后 nearest 降低，风险标签进入 WARNING 或 DANGER，reason 中出现近距障碍、前方目标或传感器状态说明。

### 7. 现场讲解词
这里展示从感知到风险表达的闭环。系统把 LiDAR 最近距离、视觉检测、模块在线状态和策略约束汇总成统一风险等级；硬件告警输出采用手动 arm 策略，现场默认展示软件告警和 UI 告警。

### 8. 截图建议
`overview` 风险摘要、`lidar` nearest 和 Web `/api/risk`。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 5：WHEELTEC H30 姿态数据读取与姿态状态显示

### 1. 演示目标
展示 H30 只读输出 pitch、roll、yaw，显示零点校准状态；yaw 仅显示，不作为核心风险融合输入。

### 2. 推荐演示入口
Product Console `h30_imu` 页面；Web `/api/sensors`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/serial/by-id 2>/dev/null || true
./scripts/run_rc12_helmet_product_console.sh --lang zh --page h30_imu --display-scale 0.85 --mode live --enable-h30-ui
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
H30 页面显示 pitch、roll、yaw、零点校准、串口状态和更新时间；轻微转动时数值变化。

### 7. 现场讲解词
这一页展示 WHEELTEC H30 惯导的只读姿态数据。系统读取 pitch、roll、yaw，并显示零点校准状态；当前 yaw 只作为显示信息，不参与核心风险融合。

### 8. 截图建议
Product Console `h30_imu` 页面。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 6：WHEELTEC G60 GNSS 实时定位 / 室内 no-fix / 外场日志回放演示

### 1. 演示目标
展示 G60 NMEA0183 只读解析能力；室外或窗边有卫星时显示真实经纬度、卫星数、高度、速度、航向和本地轨迹；室内 no-fix 时不伪造坐标，风险贡献为 0；现场无卫星时可回放外场真实采集日志。

### 2. 推荐演示入口
本地 UI 页面：Product Console `g60_gnss` 页面；终端脚本：`visionguard_g60_live_fix_probe.py`、`visionguard_g60_outdoor_capture.py`、`visionguard_g60_replay_log.py`；报告入口：`reports/g60/live_fix/` 与 `reports/g60/outdoor_logs/`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard` 并激活虚拟环境。
2. 先运行 live fix probe，确认串口是否打开、NMEA 是否接收、当前是否 fix。
3. 打开 Product Console 的 `g60_gnss` 页面，查看 LIVE G60_FIX、LIVE G60_NO_FIX、STALE/UNAVAILABLE 或 REPLAY 状态。
4. 如果需要证明室外定位能力，将天线放到窗边或室外开阔处，运行 outdoor capture 采集真实 NMEA 和 CSV。
5. 如果答辩现场在室内无法 fix，使用 `--g60-replay` 回放已采集的外场日志，并明确说明 REPLAY / OUTDOOR LOG / NOT LIVE GNSS。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate

# A. 实时读取与定位尝试，只读，不发送任何 G60 命令
.venv/bin/python scripts/visionguard_g60_live_fix_probe.py --seconds 90 --save-raw

# B. 打开 G60 页面
./scripts/run_rc12_helmet_product_console.sh --lang zh --page g60_gnss --display-scale 0.85 --mode live --enable-g60-ui

# C. 外场采集：天线放到窗边/室外开阔处
.venv/bin/python scripts/visionguard_g60_outdoor_capture.py --seconds 180 --save-raw --require-fix

# D. 室内回放外场日志，必须标注 replay，不说成实时定位
./scripts/run_rc12_helmet_product_console.sh --lang zh --page g60_gnss --display-scale 0.85 --mode replay --g60-replay reports/g60/outdoor_logs/<session>/parsed_fix.csv
```

### 5. Web / UI 打开方式
本项优先使用 Product Console `g60_gnss` 页面。Web Dashboard 可作为状态复核入口，查看 `/api/state` 中的 `g60`、`g60_nmea`、`g60_truthfulness` 字段。replay 演示以本地 Product Console 为主，页面必须显示 REPLAY / OUTDOOR LOG / NOT LIVE GNSS。

### 6. 评委应看到的现象
LIVE + G60_FIX 时，页面显示经纬度、高度、卫星数、HDOP、速度、航向、UTC 时间和本地二维轨迹；LIVE + G60_NO_FIX 时，页面显示串口、NMEA 行数、sentence 类型、可见卫星/HDOP 等信息，同时明确室内 no-fix 正常、不参与风险、不伪造经纬度；REPLAY 时，页面显示外场日志回放标签和定位字段，不把它说成实时 GNSS。

### 7. 现场讲解词
这一页展示 WHEELTEC G60 的 GNSS 接入。系统实时读取 NMEA0183 数据，解析 GGA、RMC、GSA、GSV、VTG 等语句。当室外或窗边获得有效 fix 时，界面显示经纬度、卫星数、高度、速度、航向和本地轨迹；如果在室内没有 fix，系统不会伪造坐标，而是明确显示 G60_NO_FIX，并且不参与风险计算。为了保证现场演示稳定，我们也支持回放外场真实采集的 G60 日志，页面会明确标注 replay，不把它说成实时定位。

### 8. 截图建议
建议准备 5 类截图：`LIVE G60_FIX` 页面、`LIVE G60_NO_FIX` 页面、`OUTDOOR_LOG REPLAY` 页面、`live_fix_probe` 终端输出、`outdoor_capture summary.md`。推荐命名：`task06_g60_live_fix.png`、`task06_g60_live_no_fix.png`、`task06_g60_outdoor_replay.png`、`task06_g60_live_probe_terminal.png`。

### 9. 异常备用方案
室内 no-fix 是正常 GNSS 状态，不等于失败；如果现场没有有效 fix，把天线接到 G60 主体，放到窗边或室外开阔处，接收面朝天空，远离电脑、金属架和墙体遮挡，等待 30-120 秒。若仍无 fix，展示 live no-fix 报告或 replay 外场真实日志；REPLAY 不能说成实时定位，不能伪造经纬度，G60 no-fix 不参与风险。

## 任务 7：YOLO / OpenVINO / Intel NPU 端侧目标检测演示

### 1. 演示目标
展示主摄画面中的 YOLO 检测框、中文类别、置信度、位置描述、推理延迟和设备信息。

### 2. 推荐演示入口
Product Console `yolo_openvino` 与 `cameras`；YOLO live debug、benchmark、vehicle demo。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page yolo_openvino --display-scale 0.85 --mode live --enable-cameras --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
.venv/bin/python scripts/visionguard_yolo_live_debug.py --seconds 20 --threshold 0.20 || true
.venv/bin/python scripts/visionguard_yolo_vehicle_demo_check.py --image assets/yolo_demo/car_demo.jpg --threshold 0.20 || true
.venv/bin/python scripts/visionguard_yolo_openvino_benchmark.py --seconds 20 || true
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
画面出现人员检测框和“人员（中部）0.85”等标签；车辆类在离线 demo 图中聚合为“车辆”；右侧显示 OpenVINO、NPU/CPU、模型路径、延迟、推理 FPS、阈值和检测数量。

### 7. 现场讲解词
这一项展示 Intel 端侧 AI 推理能力。系统用 YOLO 与 OpenVINO 完成目标检测，将 person 显示为“人员”，将 car、bus、truck、motorcycle、bicycle 聚合为“车辆”。所有框和置信度来自真实推理输出；车辆 demo 图片会明确标注为离线识别。

### 8. 截图建议
`yolo_openvino` 页面、`cameras` 页面检测框、`reports/yolo/vehicle_demo/*.png`。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 8：多源感知状态融合与风险等级表达演示

### 1. 演示目标
展示三摄、LiDAR、H30、G60、YOLO 状态如何进入统一状态汇总，并形成风险等级、原因和真实性标签。

### 2. 推荐演示入口
Product Console `overview`/`topology`；Web `/api/state`、`/api/risk`、`/api/readiness`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page topology --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8
curl http://127.0.0.1:8016/api/state
curl http://127.0.0.1:8016/api/risk
```

### 5. Web / UI 打开方式
本地 Web 后端启动：
```bash
cd /home/su/桌面/visionguard
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
本机访问 `http://127.0.0.1:8016/`；局域网访问前运行 `hostname -I`，再访问 `http://<DK2500_IP>:8016/`。可复核 API：`/api/state`、`/api/health`、`/api/readiness`、`/api/performance`、`/api/frame/front_main`、`/api/yolo`、`/api/risk`、`/api/truthfulness`、`/api/voice`。

### 6. 评委应看到的现象
拓扑页显示传感器层、状态汇总、风险融合、本地 UI、Web Dashboard、alerts manager 和日志报告链路；风险标签显示等级、原因、更新时间和传感器贡献。

### 7. 现场讲解词
这一页展示 VisionGuard 的多源融合逻辑。三路摄像头、LiDAR、H30、G60 和 YOLO 汇入统一状态模型，再形成风险等级和原因，同时保留 no-fix、display only、software only 等边界。

### 8. 截图建议
`topology` 页面和 `/api/state` JSON。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 9：本地 Product Console 多页面可视化展示

### 1. 演示目标
展示本地中文 Product Console 的 overview、cameras、h30、g60、lidar、yolo、topology、readiness、voice_health、truthfulness、demo 页面。

### 2. 推荐演示入口
本地 UI 页面；快捷键 1/2/3/4/5/6/7/8/9/T/0。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
./scripts/run_rc12_helmet_product_console.sh --lang zh --page readiness --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
评委看到中文页面、状态条、传感器卡片、实时画面或专业占位、风险标签、就绪矩阵和真实性边界。

### 7. 现场讲解词
Product Console 是本项目的本地产品化展示界面。它把传感器、AI 推理、风险、Web、就绪度和真实性边界组织成多个中文页面，适合比赛现场快速切换。

### 8. 截图建议
overview、cameras、lidar、yolo_openvino、readiness、truthfulness 页面。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 10：Web Dashboard 局域网状态展示

### 1. 演示目标
展示 DK2500 上运行的 Web Dashboard 和 API，让评委或队友从浏览器查看系统状态、健康、就绪度、性能和帧输出。

### 2. 推荐演示入口
Web Dashboard 页面 + API 地址。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
hostname -I
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
curl http://127.0.0.1:8016/api/state
curl http://127.0.0.1:8016/api/health
curl http://127.0.0.1:8016/api/readiness
curl http://127.0.0.1:8016/api/performance
```

### 5. Web / UI 打开方式
本地 Web 后端启动：
```bash
cd /home/su/桌面/visionguard
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
本机访问 `http://127.0.0.1:8016/`；局域网访问前运行 `hostname -I`，再访问 `http://<DK2500_IP>:8016/`。可复核 API：`/api/state`、`/api/health`、`/api/readiness`、`/api/performance`、`/api/frame/front_main`、`/api/yolo`、`/api/risk`、`/api/truthfulness`、`/api/voice`。

### 6. 评委应看到的现象
浏览器显示中文 Dashboard，包含硬件状态、YOLO、LiDAR、G60、risk、readiness 和 performance；API 返回 JSON。

### 7. 现场讲解词
Web Dashboard 用于把 DK2500 的本地状态发布到局域网，便于 Windows 端或手机查看。它和 Product Console 共用状态模型，但 Web 不允许远程打开硬件告警输出。

### 8. 截图建议
Web 首页、`/api/state`、`/api/readiness`、`/api/performance`。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 11：数据记录、伪标注复核与 YOLO 导出流程入口演示

### 1. 演示目标
展示从实时采集到 dataset session、pseudo label review 和 YOLO dataset export 的入口；强调伪标签不是人工真值，export 不是训练完成。

### 2. 推荐演示入口
终端命令 + 已生成 dataset/report 文件。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
.venv/bin/python scripts/visionguard_rc9_dataset_capture.py --seconds 20 --fps 5 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --enable-yolo --yolo-mode real --yolo-device NPU --prefer-int8 --session-name demo_session_$(date +%Y%m%d_%H%M%S)
.venv/bin/python scripts/visionguard_rc9_pseudo_label_review.py --session datasets/visionguard/sessions/<session> --min-conf 0.25 --class-filter person,car,truck,bus,bicycle,motorcycle
.venv/bin/python scripts/visionguard_rc9_export_yolo_dataset.py --session datasets/visionguard/sessions/<session> --allow-pseudo
```

### 5. Web / UI 打开方式
本项优先使用 Product Console 本地页面；如需 Web 复核，可启动 Web Dashboard 后查看 `/api/state`、`/api/health`、`/api/readiness`、`/api/performance` 或对应模块 API。

### 6. 评委应看到的现象
终端或目录中出现 session、frames、pseudo labels、export dataset 结构；脚本显示 labels_are_pseudo，不显示训练完成或 mAP 指标。

### 7. 现场讲解词
这一项展示数据闭环入口。系统可以记录现场感知数据，并基于模型输出生成伪标签，后续进入人工复核和 YOLO 格式导出；伪标签不是人工真值，导出数据集也不等于完成训练。

### 8. 截图建议
dataset session 目录、pseudo review 终端输出和 export 结果。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

## 任务 12：Readiness Matrix 与 Truthfulness Flags 真实性边界展示

### 1. 演示目标
展示系统哪些模块已接入、哪些是后续扩展、哪些只作为演示参考，用真实性边界回答评委追问。

### 2. 推荐演示入口
Product Console `readiness`、`truthfulness`、`demo`；`scripts/visionguard_rc12_readiness_matrix.py`。

### 3. 具体操作步骤
1. 打开终端，进入 `/home/su/桌面/visionguard`。
2. 执行本任务命令，打开对应 Product Console 页面、Web 页面或报告入口。
3. 让评委查看本任务的关键区域。
4. 若现场设备被占用或暂时无数据，切换到日志复核、历史截图或 headless check，不把备用材料说成实时结果。

### 4. 需要输入的命令
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page readiness --display-scale 0.85 --mode live
./scripts/run_rc12_helmet_product_console.sh --lang zh --page truthfulness --display-scale 0.85 --mode live
.venv/bin/python scripts/visionguard_rc12_readiness_matrix.py
cat reports/rc12/readiness_matrix.md 2>/dev/null || true
cat reports/rc12/truthfulness_flags.md 2>/dev/null || true
```

### 5. Web / UI 打开方式
本地 Web 后端启动：
```bash
cd /home/su/桌面/visionguard
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
本机访问 `http://127.0.0.1:8016/`；局域网访问前运行 `hostname -I`，再访问 `http://<DK2500_IP>:8016/`。可复核 API：`/api/state`、`/api/health`、`/api/readiness`、`/api/performance`、`/api/frame/front_main`、`/api/yolo`、`/api/risk`、`/api/truthfulness`、`/api/voice`。

### 6. 评委应看到的现象
Readiness Matrix 显示演示能力；Truthfulness Flags 明确 AI Voice 未接入控制闭环、Nano/Arduino 未由 DK2500 控制、没有正式 mAP/precision/recall、室内地图点不是 GNSS fix。

### 7. 现场讲解词
最后展示 Readiness Matrix 和 Truthfulness Flags。Readiness 说明系统工程完成度，Truthfulness 说明我们没有把未完成验证写成已完成。

### 8. 截图建议
`readiness` 和 `truthfulness` 页面。

### 9. 异常备用方案
如果现场硬件被占用、无 DISPLAY、串口无输出或 NPU 不可用，切换到 headless check、历史报告、日志复核或已保存截图；备用材料必须标注为“日志复核/历史截图/离线 demo”，不能说成实时结果。G60 室内 no-fix 是正常状态，不伪造经纬度；车辆 demo 是离线图片，不写成现场道路识别。

