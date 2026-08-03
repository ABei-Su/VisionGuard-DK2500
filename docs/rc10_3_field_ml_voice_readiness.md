# RC10.3 Field, ML, and Voice Readiness

RC10.3 adds readiness checks for work that cannot be honestly completed indoors without field testing, manual annotation, or a confirmed voice-module protocol.

## Field Readiness

Run:

```bash
.venv/bin/python scripts/visionguard_rc10_3_field_readiness_check.py
```

Outputs:

- `reports/rc10_3/field_readiness.json`
- `reports/rc10_3/field_readiness.md`

The checker reports outdoor G60 first fix and LiDAR open-field validation as `NOT_VERIFIED` unless real non-demo evidence exists. Indoor `G60_NO_FIX` is expected and is not treated as a failure.

## Dataset Readiness

Run:

```bash
.venv/bin/python scripts/visionguard_rc10_3_dataset_readiness_check.py
```

Outputs:

- `reports/rc10_3/dataset_readiness.json`
- `reports/rc10_3/dataset_readiness.md`

Demo sessions do not count as real field datasets. Pseudo labels do not count as manual ground truth. Only human-accepted review labels can make manual ground truth available.

## ML Readiness

Run:

```bash
.venv/bin/python scripts/visionguard_rc10_3_ml_readiness_check.py
```

Outputs:

- `reports/rc10_3/ml_readiness.json`
- `reports/rc10_3/ml_readiness.md`

Without manual ground truth, RC10.3 must report:

- `TRAINING_READY=False`
- `custom_model_trained=False`
- `MAP_AVAILABLE=False`
- `precision_recall_available=False`

No model is trained by this pack, and no mAP/precision/recall is claimed.

## Voice Read-only Probe

Run:

```bash
.venv/bin/python scripts/visionguard_rc10_3_voice_probe.py --port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 --seconds 5 --read-only
```

Outputs:

- `reports/rc10_3/voice_module_status.json`
- `reports/rc10_3/voice_module_status.md`
- `logs/rc10_3/voice_probe_raw_<timestamp>.txt`

The probe opens candidate serial ports for reading only. It never sends playback, query, initialization, alert, or control bytes. USB presence does not mean protocol confirmation.
