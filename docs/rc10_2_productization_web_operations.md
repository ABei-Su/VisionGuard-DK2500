# RC10.2 Productization & Web Operations Pack

RC10.2 is a presentation and operations layer built on the already verified
RC10 stack. It does not replace or modify fusion algorithms, sensor drivers,
YOLO inference internals, TTC/risk logic, alerts, STM32 integration, or voice
module control.

## What RC10.2 Adds

- A productized local OpenCV console with larger cards, clearer risk display,
  sensor status panels, voice USB status, and truthfulness flags.
- A reusable all-page screenshot exporter and clean contact sheet generator.
- A standard-library Web Dashboard wrapper using the existing RC10 `http.server`
  implementation and local HTML/CSS/JS assets.
- A read-only voice probe report for the USB voice candidate.
- A status report that keeps outdoor validation, manual ground truth, custom
  training, and mAP/precision/recall marked as not verified.

## Truthfulness Boundaries

- G60 indoor no-fix is expected and must not be converted into a fake fix.
- Demo GNSS/LiDAR/YOLO/fusion data is simulated and not field validation.
- Pseudo labels are not manual ground truth.
- Custom model trained remains NO.
- mAP/precision/recall remains NOT VERIFIED.
- STM32 is not connected to DK2500 in this stage.
- Voice USB protocol is unknown unless a real protocol is confirmed later.

## Commands

Compile:

```bash
.venv/bin/python -m compileall src/visionguard/ui src/visionguard/web src/visionguard/demo src/visionguard/ml src/visionguard/voice scripts/visionguard_rc10_2_product_console.py scripts/visionguard_rc10_2_visual_showcase.py scripts/make_rc10_2_showcase_contact_sheet.py
```

Generate product screenshots:

```bash
.venv/bin/python scripts/visionguard_rc10_2_visual_showcase.py --mode demo --headless --out-dir reports/rc10_2/product_pages
```

Generate contact sheet:

```bash
.venv/bin/python scripts/make_rc10_2_showcase_contact_sheet.py --input-dir reports/rc10_2/product_pages --out reports/rc10_2/rc10_2_product_contact_sheet.png
```

Run visual acceptance:

```bash
bash scripts/run_rc10_2_visual_acceptance.sh
```

Run full indoor showcase:

```bash
bash scripts/run_rc10_2_full_indoor_showcase.sh
```
