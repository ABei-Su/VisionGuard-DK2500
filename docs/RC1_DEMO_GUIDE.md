# RC1 Demo Guide

## MobaXterm Display

Check:

```bash
echo $DISPLAY
```

If there is no output, RC1 will run headless. Do not force OpenCV windows without DISPLAY.

## One-Command Demo

```bash
bash scripts/run_rc1_npu_demo.sh
```

## One-Command Recording

```bash
bash scripts/record_rc1_npu_demo.sh
```

## Export Artifacts

```bash
bash scripts/export_rc1_release.sh
```

The package is written to `/home/su/桌面/visionguard_rc1_release_YYYYMMDD_HHMMSS.tar.gz`.

## Demo Talking Points

- Three cameras provide front, rear-left, and rear-right visual coverage.
- T-mini Plus LiDAR provides 360-degree proximity information.
- OpenVINO NPU runs the current YOLO baseline.
- The system filters irrelevant COCO classes for riding safety.
- TTC and LiDAR fusion drive the risk decision.
- RC1 supports headless operation, GUI operation, recording, metrics, and report generation.

## Do Not Claim

- Do not say the custom VisionGuard model is trained.
- Do not say precision/recall or mAP is validated without labels.
- Do not say NNCF INT8 is complete unless `nncf` is installed and quantization has actually run.

