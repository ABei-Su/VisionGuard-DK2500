# RC10.1 Visual Excellence

RC10.1 is a visual polish layer for the RC10 local Product Console and Web Dashboard. It does not replace RC8/RC9/RC10 runtime logic and does not change sensor parsing, fusion rules, alerts, or model loading.

## Scope

- Larger 1920x1080 product-console screenshots for overview, cameras, safety, LiDAR, pose, GNSS, YOLO, health, recording, and demo pages.
- Cleaner contact sheet export without large labels covering the UI.
- A polished dark web dashboard with large metrics, sensor cards, canvases, camera panels, health status, voice status, and truthfulness flags.
- Static web preview export for review when no browser automation is available.

## Safety Boundaries

- Alerts remain OFF.
- STM32 alert hardware is not connected or controlled.
- The AI voice module is shown as USB/read-only/protocol unknown until a real protocol is confirmed.
- No H30/G60 configuration writes are sent.
- G60 no-fix never contributes risk.
- H30 yaw and G60 course remain display-only.
- Demo data is clearly marked as simulated and not real-world validation.

## Truthfulness Flags

The UI and Web Dashboard continue to display:

- Outdoor G60 first fix: NOT VERIFIED.
- Outdoor LiDAR validation: NOT VERIFIED.
- Manual ground truth: NO unless accepted human labels exist.
- Custom model trained: NO.
- mAP/precision/recall: NOT VERIFIED.
- STM32: NOT CONNECTED TO DK2500.
- Voice protocol: UNKNOWN / READ_ONLY.

## Commands

Generate the local product screenshots:

```bash
.venv/bin/python scripts/visionguard_rc10_visual_showcase.py \
  --mode live \
  --headless \
  --seconds 3 \
  --out-dir reports/rc10_1/product_pages \
  --window-width 1920 \
  --window-height 1080
```

Build a clean contact sheet:

```bash
.venv/bin/python scripts/make_rc10_showcase_contact_sheet.py \
  --input-dir reports/rc10_1/product_pages \
  --out reports/rc10_1/rc10_1_product_contact_sheet.png
```

Run the visual acceptance smoke test:

```bash
bash scripts/run_rc10_visual_acceptance.sh
```
