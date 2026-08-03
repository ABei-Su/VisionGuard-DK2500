# OpenVINO / YOLO 接入说明

## 1. 当前状态

- 三摄已经 REAL：`front_main / rear_left / rear_right` 均为真实 USB 摄像头。
- YOLO 当前为 REAL。
- 当前 HUD 上 `YOLO [REAL]` 的检测框来自真实 OpenVINO 模型。
- 当前只对 `front_main` 做真实 YOLO 推理，`rear_left/rear_right` 只显示画面。

## 2. 安装 OpenVINO

建议先激活虚拟环境：

```bash
source .venv/bin/activate
python -m pip install -r requirements-openvino.txt
python scripts/check_openvino_env.py
```

说明：OpenVINO 不加入主 `requirements.txt`，避免基础环境过重。OpenVINO 是可选增强依赖，不影响当前三摄 mock/real 混合演示。如果当前 pip 源或 OpenVINO 版本不再提供 `openvino-dev`，可以先只安装 `openvino`，基础测试仍不依赖它。

## 3. 模型准备

`models/` 目录支持：

- `.onnx`
- `.xml/.bin` OpenVINO IR

初期建议先用 ONNX 或已经转好的 IR。不要一开始就追求 NPU，先 CPU 跑通；CPU 跑通后再尝试 GPU、NPU 或 AUTO。

## 4. 分阶段接入路线

1. OpenVINO 环境检查：`python scripts/check_openvino_env.py`。
2. 准备 YOLO 模型，放入 `models/`。
3. 新增单路 `front_main` 推理测试脚本。
4. `yolo mode` 仍保持 mock，但通过独立脚本验证 real 推理。
5. 确认后将 `configs/hardware.yaml` 中 `yolo.mode` 改成 `real`。
6. HUD 显示 `YOLO [REAL]`。
7. 扩展到 `rear_left/rear_right`，或按性能决定只对 `front_main` 实时推理。

## 5. 性能建议

- 先使用 640x480 输入。
- 先单路 `front_main` 推理。
- 后视摄像头可以降低频率，例如每 3 到 5 帧检测一次。
- 三路同时 YOLO 可能计算压力大。
- 可采用 `front_main` 高频、`rear_left/rear_right` 低频策略。
- OpenVINO device 推荐顺序：CPU -> GPU -> NPU/AUTO。
- 真正上 NPU 前先确认模型兼容性。

## 6. 回退方案

如果 OpenVINO 或模型有问题，只要把 `yolo.mode` 改回 `mock`，就能回到当前稳定三摄演示状态。

## 7. 独立单路 YOLO 测试脚本

当前已经新增 `scripts/test_openvino_yolo.py`，用于在不改主系统配置的情况下验证真实 OpenVINO YOLO 推理。这些命令也可用于回归验证；当前 `configs/hardware.yaml` 里的 `yolo.mode` 已经是 `real`。

ONNX 单路测试，并保存最后一帧检测图：

```bash
source .venv/bin/activate
python scripts/test_openvino_yolo.py --model models/yolov8n.onnx --camera front_main --device CPU --frames 30 --output data/openvino_yolo_test.jpg
```

OpenVINO IR 单路测试，并保存最后一帧检测图：

```bash
python scripts/test_openvino_yolo.py --model models/yolov8n_openvino_model/yolov8n.xml --camera front_main --device CPU --frames 30 --output data/openvino_yolo_test_ir.jpg
```

实时预览：

```bash
python scripts/test_openvino_yolo.py --model models/yolov8n.onnx --camera front_main --device CPU --preview --frames 99999
```

如果当前 SSH 终端没有 `DISPLAY`，不要使用 `--preview`，脚本会给出清晰提示，避免 OpenCV Qt 崩溃。

脚本会打印：OpenVINO version、available devices、selected device、model path、input shape、output shape，以及每帧 inference time、approx FPS、detection count 和检测框。

只有在以下条件都满足后，才考虑把 `yolo.mode` 从 `mock` 改成 `real`：

1. ONNX 或 IR 模型能稳定加载。
2. `front_main` 单路推理能稳定运行至少几十秒。
3. 输出框位置、类别和置信度可信。
4. CPU/GPU/NPU 设备选择和帧率满足演示需求。
5. 回退路径确认可用，即改回 `mock` 后主 demo 仍稳定。

## 8. 接入主系统 real 模式

真实 YOLO 已经安全接入主系统，当前稳定配置为 `yolo.mode: real`。需要回退演示或排障时再切回 `mock`。

将 `configs/hardware.yaml` 中 YOLO 配置改为：

```yaml
yolo:
  enabled: true
  mode: real
  model: models/yolov8n_openvino_model/yolov8n.xml
  device: CPU
  conf: 0.25
  input_size: 640
  camera: front_main
```

然后运行主系统：

```bash
source .venv/bin/activate
python scripts/run_visionguard_demo.py --duration 30 --log-every 1
```

无窗口验证：

```bash
python scripts/run_visionguard_demo.py --duration 10 --no-hud
```

当前主系统只对 `front_main` 做真实 YOLO 推理，`rear_left` 和 `rear_right` 只显示摄像头画面，不参与 YOLO。HUD 会显示 `YOLO [REAL]`，真实检测框不会带 `MOCK` 前缀。

回退方式很简单：把 `configs/hardware.yaml` 中 `yolo.mode` 改回 `mock`，再运行：

```bash
python scripts/run_visionguard_demo.py --duration 5 --no-hud
```

回退后 HUD 显示 `YOLO [MOCK]`，检测框重新来自模拟数据并带 `MOCK` 标记。

## 9. YOLO 类别过滤

头盔安全场景不需要保留 COCO 全部类别。当前推荐在 `configs/hardware.yaml` 的 `yolo` 下配置：

```yaml
yolo:
  allowed_classes:
    - person
    - bicycle
    - car
    - motorcycle
    - bus
    - truck
    - traffic light
    - stop sign
```

启用后，主系统真实 YOLO 只保留这些交通/安全相关类别，会过滤 `tv`、`toilet`、`chair`、`cup` 等无关类别。

独立测试脚本也支持临时过滤：

```bash
python scripts/test_openvino_yolo.py --model models/yolov8n_openvino_model/yolov8n.xml --camera front_main --device CPU --frames 30 --output data/openvino_yolo_filtered.jpg --allowed-classes person,bicycle,car,motorcycle,bus,truck,"traffic light","stop sign"
```

如果需要临时关闭过滤，把 `allowed_classes` 留空或从 `hardware.yaml` 删除即可；测试脚本不传 `--allowed-classes` 时也不会过滤。
