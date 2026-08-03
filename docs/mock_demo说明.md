# VisionGuard Mock Demo 说明

## 安装依赖

```bash
sudo apt update
sudo apt install -y python3.12-venv python3-pip
cd /home/su/桌面/visionguard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 运行 mock 自检

```bash
source .venv/bin/activate
python scripts/run_all_mock.py
python -m pytest -q
```

## 运行无窗口 demo

适合 Remote SSH、无 HDMI 屏幕或只看日志的场景：

```bash
python scripts/run_visionguard_demo.py --mock --duration 30 --no-hud
```

默认日志每 0.5 秒输出一次，可调整：

```bash
python scripts/run_visionguard_demo.py --mock --duration 30 --no-hud --log-every 1.0
```

需要逐帧调试时：

```bash
python scripts/run_visionguard_demo.py --mock --duration 5 --no-hud --debug
```

## 录制 MP4

默认录制 30 秒 scripted 场景，输出到 `data/mock_demo_YYYYMMDD_HHMMSS.mp4`：

```bash
python scripts/record_mock_demo.py
```

指定输出文件：

```bash
python scripts/record_mock_demo.py --duration 30 --fps 20 --width 1280 --height 720 --output data/visionguard_answer_demo.mp4
```

快速测试：

```bash
python scripts/record_mock_demo.py --duration 3 --output data/test_mock_demo.mp4
```

## Scripted 场景时间线

- 0~5s：正常骑行，前后方安全，风险等级 SAFE。
- 5~10s：后方出现静止/远距离目标，风险等级 NOTICE。
- 10~15s：运动目标靠近，风险等级 WARNING。
- 15~20s：目标快速逼近，TOF/TTC 触发 DANGER。
- 20~25s：语音确认 `warning_ack`，目标开始远离。
- 25~30s：目标离开危险范围，恢复 SAFE。

## 后续接真实摄像头

先保持其他模块 mock，只切摄像头：

```yaml
cameras:
  front:
    mode: real
    device: /dev/video0
  rear:
    mode: real
    device: /dev/video1
```

然后测试：

```bash
python scripts/list_cameras.py
python scripts/test_camera.py --camera front --real --preview
python scripts/test_camera.py --camera rear --real --preview
```

确认 `/dev/video0` 和 `/dev/video1` 对应关系后，再逐个切换 IMU、TOF、雷达和 YOLO。
