# VisionGuard 12 项功能演示截图清单

> 只读整理说明：本文件基于当前工程中已经存在的脚本、配置、报告和页面入口整理，用于比赛现场演示与答辩准备。本次未运行 Product Console、未打开摄像头、未占用 LiDAR/H30/G60/AI Voice 串口，也未修改主程序源码。

> 相机映射提示：当前工程 `configs/helmet_mount_calibration.json` 记录的头盔演示绑定为 `front_main=/dev/video4`、`rear_left=/dev/video0`、`rear_right=/dev/video2`，且 `rear_left.flip_horizontal=True`。如果现场说明或旧文档写成其他顺序，请以演示前 `device_probe` 和 Product Console 启动输出为准，不在答辩现场临时改底层映射。

| 任务 | 截图位置 | 建议文件名 | 用途 |
|---:|---|---|---|
| 1 | 终端命令 + 已生成报告/日志文件 + Product Console `overview` 页面。 | `task01_overview_selfcheck.png / task01_device_probe_terminal.png` | Product Console `overview` 页面和终端 `device_probe` 输出。 |
| 2 | Product Console `cameras` 页面；备用入口 `scripts/list_cameras.py`。 | `task02_three_cameras_live.png` | Product Console `cameras` 页面。 |
| 3 | Product Console `lidar` 页面；备用脚本 `test_tmini_plus_lidar.py`。 | `task03_lidar_pointcloud_nearest.png` | Product Console `lidar` 页面。 |
| 4 | Product Console `overview`/`lidar`/`topology`；Web `/api/risk`。 | `task04_risk_warning.png` | `overview` 风险摘要、`lidar` nearest 和 Web `/api/risk`。 |
| 5 | Product Console `h30_imu` 页面；Web `/api/sensors`。 | `task05_h30_pose_display.png` | Product Console `h30_imu` 页面。 |
| 6 | Product Console `g60_gnss` + live probe + outdoor/replay reports | `task06_g60_live_fix.png` / `task06_g60_live_no_fix.png` / `task06_g60_outdoor_replay.png` / `task06_g60_live_probe_terminal.png` | 展示 G60 三层演示：实时 fix、室内 no-fix、外场日志回放；replay 明确非实时 |
| 7 | Product Console `yolo_openvino` 与 `cameras`；YOLO live debug、benchmark、vehicle demo。 | `task07_yolo_person_overlay.png / task07_vehicle_demo.png` | `yolo_openvino` 页面、`cameras` 页面检测框、`reports/yolo/vehicle_demo/*.png`。 |
| 8 | Product Console `overview`/`topology`；Web `/api/state`、`/api/risk`、`/api/readiness`。 | `task08_multisource_fusion_topology.png` | `topology` 页面和 `/api/state` JSON。 |
| 9 | 本地 UI 页面；快捷键 1/2/3/4/5/6/7/8/9/T/0。 | `task09_product_console_pages.png` | overview、cameras、lidar、yolo_openvino、readiness、truthfulness 页面。 |
| 10 | Web Dashboard 页面 + API 地址。 | `task10_web_dashboard.png / task10_api_state.png` | Web 首页、`/api/state`、`/api/readiness`、`/api/performance`。 |
| 11 | 终端命令 + 已生成 dataset/report 文件。 | `task11_dataset_capture_export.png` | dataset session 目录、pseudo review 终端输出和 export 结果。 |
| 12 | Product Console `readiness`、`truthfulness`、`demo`；`scripts/visionguard_rc12_readiness_matrix.py`。 | `task12_readiness_matrix.png / task12_truthfulness_flags.png` | `readiness` 和 `truthfulness` 页面。 |

## 报告使用注意
1. 实时截图用于证明现场状态，历史截图只能标注为历史日志或备用复核。
2. 车辆 demo 图片识别截图只能标注为本地离线 demo，不写成实时道路主摄结果。
3. G60 室内截图如果是 no-fix，应标注室内 no-fix/no-risk，不写成定位成功。
4. Readiness 和 Truthfulness 截图建议放在答辩末尾，用于说明系统边界。
