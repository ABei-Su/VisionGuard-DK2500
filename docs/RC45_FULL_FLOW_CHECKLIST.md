# RC4.5 Full Flow Checklist

Run:

```bash
python3 -m compileall -q src scripts tests
bash scripts/final_pre_hw_check_rc45.sh
bash scripts/record_rc45_polished_mock_demo.sh
```

If `DISPLAY` is available, run the window demo:

```bash
.venv/bin/python scripts/visionguard_final_console_rc45_polished.py \
  --display-scale 0.65 --seconds 30 --yolo-mode auto --yolo-cameras all \
  --yolo-device NPU --auto-device --class-profile riding --ui-mode demo \
  --prefer-int8 --usb-imu-enable --usb-imu-mock --gps-enable --gps-mock --voice-probe
```
