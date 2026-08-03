# VisionGuard 12 项功能演示命令速查表

> 只读整理说明：本文件基于当前工程中已经存在的脚本、配置、报告和页面入口整理，用于比赛现场演示与答辩准备。本次未运行 Product Console、未打开摄像头、未占用 LiDAR/H30/G60/AI Voice 串口，也未修改主程序源码。

> 相机映射提示：当前工程 `configs/helmet_mount_calibration.json` 记录的头盔演示绑定为 `front_main=/dev/video4`、`rear_left=/dev/video0`、`rear_right=/dev/video2`，且 `rear_left.flip_horizontal=True`。如果现场说明或旧文档写成其他顺序，请以演示前 `device_probe` 和 Product Console 启动输出为准，不在答辩现场临时改底层映射。

## 基础进入
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
```

## 演示前检查
```bash
pwd
.venv/bin/python --version
.venv/bin/python scripts/check_openvino_env.py
.venv/bin/python scripts/probe_openvino_devices.py || true
ls -l /dev/video* 2>/dev/null || true
ls -l /dev/serial/by-id 2>/dev/null || true
.venv/bin/python scripts/list_cameras.py --max-index 8
.venv/bin/python scripts/check_usb_topology.py
.venv/bin/python scripts/check_uart_devices.py
.venv/bin/python scripts/visionguard_rc12_device_probe.py --print-json
ss -ltnp | grep 8016 || true
hostname -I
```

## Product Console
```bash
./scripts/run_rc12_helmet_product_console.sh --lang zh --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
页面快捷键：`1 overview`、`2 cameras`、`3 h30_imu`、`4 g60_gnss`、`5 lidar`、`6 yolo_openvino`、`7 topology`、`8 readiness`、`9 voice_health`、`T truthfulness`、`0 demo`。

## Web Dashboard
```bash
PORT=8016 ./scripts/run_rc12_helmet_web_dashboard.sh --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```
访问：`http://127.0.0.1:8016/`，局域网访问：`http://<DK2500_IP>:8016/`。

## API
```bash
curl http://127.0.0.1:8016/api/state
curl http://127.0.0.1:8016/api/health
curl http://127.0.0.1:8016/api/readiness
curl http://127.0.0.1:8016/api/performance
curl http://127.0.0.1:8016/api/yolo
curl http://127.0.0.1:8016/api/risk
curl http://127.0.0.1:8016/api/truthfulness
```

## 分任务命令
### 任务 1：系统整体启动与硬件状态自检
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
pwd
.venv/bin/python --version
.venv/bin/python scripts/check_openvino_env.py
.venv/bin/python scripts/visionguard_rc12_device_probe.py --print-json
./scripts/run_rc12_helmet_product_console.sh --lang zh --page overview --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```

### 任务 2：三路 USB 摄像头多方向画面采集与显示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/video* 2>/dev/null || true
.venv/bin/python scripts/list_cameras.py --max-index 8
./scripts/run_rc12_helmet_product_console.sh --lang zh --page cameras --display-scale 0.85 --mode live --enable-cameras --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
```

### 任务 3：YDLIDAR T-mini Plus 激光雷达距离感知演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/serial/by-id 2>/dev/null || true
./scripts/run_rc12_helmet_product_console.sh --lang zh --page lidar --display-scale 0.85 --mode live --enable-lidar
.venv/bin/python scripts/test_tmini_plus_lidar.py --mode mock --frames 10
```

### 任务 4：近距离障碍物风险状态提示演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page overview --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8
curl http://127.0.0.1:8016/api/risk
```

### 任务 5：WHEELTEC H30 姿态数据读取与姿态状态显示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
ls -l /dev/serial/by-id 2>/dev/null || true
./scripts/run_rc12_helmet_product_console.sh --lang zh --page h30_imu --display-scale 0.85 --mode live --enable-h30-ui
```

### 任务 6：WHEELTEC G60 GNSS 实时定位 / 室内 no-fix / 外场日志回放演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
.venv/bin/python scripts/visionguard_g60_live_fix_probe.py --seconds 90 --save-raw
./scripts/run_rc12_helmet_product_console.sh --lang zh --page g60_gnss --display-scale 0.85 --mode live --enable-g60-ui
.venv/bin/python scripts/visionguard_g60_outdoor_capture.py --seconds 180 --save-raw --require-fix
./scripts/run_rc12_helmet_product_console.sh --lang zh --page g60_gnss --display-scale 0.85 --mode replay --g60-replay reports/g60/outdoor_logs/<session>/parsed_fix.csv
```

### 任务 7：YOLO / OpenVINO / Intel NPU 端侧目标检测演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page yolo_openvino --display-scale 0.85 --mode live --enable-cameras --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
.venv/bin/python scripts/visionguard_yolo_live_debug.py --seconds 20 --threshold 0.20 || true
.venv/bin/python scripts/visionguard_yolo_vehicle_demo_check.py --image assets/yolo_demo/car_demo.jpg --threshold 0.20 || true
.venv/bin/python scripts/visionguard_yolo_openvino_benchmark.py --seconds 20 || true
```

### 任务 8：多源感知状态融合与风险等级表达演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page topology --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8
curl http://127.0.0.1:8016/api/state
curl http://127.0.0.1:8016/api/risk
```

### 任务 9：本地 Product Console 多页面可视化展示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --display-scale 0.85 --mode live --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device NPU --prefer-int8 --det-thres 0.20
./scripts/run_rc12_helmet_product_console.sh --lang zh --page readiness --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
```

### 任务 10：Web Dashboard 局域网状态展示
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

### 任务 11：数据记录、伪标注复核与 YOLO 导出流程入口演示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
.venv/bin/python scripts/visionguard_rc9_dataset_capture.py --seconds 20 --fps 5 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --enable-yolo --yolo-mode real --yolo-device NPU --prefer-int8 --session-name demo_session_$(date +%Y%m%d_%H%M%S)
.venv/bin/python scripts/visionguard_rc9_pseudo_label_review.py --session datasets/visionguard/sessions/<session> --min-conf 0.25 --class-filter person,car,truck,bus,bicycle,motorcycle
.venv/bin/python scripts/visionguard_rc9_export_yolo_dataset.py --session datasets/visionguard/sessions/<session> --allow-pseudo
```

### 任务 12：Readiness Matrix 与 Truthfulness Flags 真实性边界展示
```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
./scripts/run_rc12_helmet_product_console.sh --lang zh --page readiness --display-scale 0.85 --mode live
./scripts/run_rc12_helmet_product_console.sh --lang zh --page truthfulness --display-scale 0.85 --mode live
.venv/bin/python scripts/visionguard_rc12_readiness_matrix.py
cat reports/rc12/readiness_matrix.md 2>/dev/null || true
cat reports/rc12/truthfulness_flags.md 2>/dev/null || true
```

## 截图生成示例
```bash
mkdir -p reports/demo_12_tasks_screenshots
./scripts/run_rc12_helmet_product_console.sh --lang zh --page overview --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
./scripts/run_rc12_helmet_product_console.sh --lang zh --page cameras --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
./scripts/run_rc12_helmet_product_console.sh --lang zh --page lidar --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
./scripts/run_rc12_helmet_product_console.sh --lang zh --page yolo_openvino --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
./scripts/run_rc12_helmet_product_console.sh --lang zh --page readiness --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
./scripts/run_rc12_helmet_product_console.sh --lang zh --page truthfulness --seconds 5 --save-screenshots-dir reports/demo_12_tasks_screenshots --screenshot-every-sec 2
```
