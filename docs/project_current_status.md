# VisionGuard 当前项目状态

## 已完成

- VS Code Remote SSH 开发环境可用。
- Codex CLI 可用。
- Python venv 可用。
- 三摄真实接入完成。
- `front_main / rear_left / rear_right` 已全部 REAL。
- HUD 三摄调试模式可用。
- mock/real 状态标注完成。
- 答辩演示视频已生成。
- 快照已生成。

## 未完成

- BNO080/BNO085 未接入。
- SDAM TOF 未接入。
- LD2410B 未接入。
- 语音模块未接入。
- YOLO 真实推理未接入。
- 真实距离估计未接入。
- 多传感器融合仍基于 mock。

## 当前稳定命令

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/list_cameras.py
python scripts/run_visionguard_demo.py --duration 30 --camera-layout-debug --log-every 1
python scripts/run_all_mock.py
python -m pytest -q
```

## 当前快照

```text
snapshots/visionguard_three_real_cameras_20260524_225447.tar.gz
```

后续每完成一个硬件或模型接入阶段，建议继续生成新的 `snapshots/` 快照。

## 下一阶段建议

优先：

- OpenVINO YOLO 环境检查。
- 模型准备。
- `front_main` 单路 YOLO 真实推理。

然后：

- BNO080 IMU 接入。
- TOF 接入。
- 雷达接入。
- 语音模块接入。

## 2026-05-25 Final Hardware-Pending Stage

- 三摄真实接入保持稳定：`front_main=/dev/video4`，`rear_left=/dev/video0`，`rear_right=/dev/video2`。
- OpenVINO YOLO 已接入主 HUD，当前 `yolo.mode=real`。
- 当前模型：`models/yolov8n_openvino_model/yolov8n.xml`，device 为 CPU。
- `allowed_classes` 已启用，只保留交通/安全相关类别。
- IMU、TOF、RADAR、VOICE 仍为 mock，等待真实硬件到货后逐个接入。
- 当前最终快照：`snapshots/visionguard_threecam_yolo_real_filtered_20260525_001413.tar.gz`。

## 交接固化状态

- 当前最终稳定状态为：三摄 REAL + YOLO REAL + IMU/TOF/RADAR/VOICE MOCK。
- `front_main=/dev/video4`，`rear_left=/dev/video0`，`rear_right=/dev/video2`。
- YOLO 使用 OpenVINO IR 模型：`models/yolov8n_openvino_model/yolov8n.xml`。
- `allowed_classes` 已生效，只保留 person、bicycle、car、motorcycle、bus、truck、traffic light、stop sign。
- 最新稳定快照：`snapshots/visionguard_threecam_yolo_real_filtered_20260525_001413.tar.gz`。
- 最新指定交付包：`deliverables/visionguard_threecam_yolo_real_package.tar.gz`。
- 下一步硬件：等待 BNO080/BNO085 到货后，优先接 CON3 I2C0 IMU。

