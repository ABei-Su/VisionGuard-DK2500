# RC6.1 Operator UI Polish

RC6.1 only improves operator-facing UI flow, command wrappers, and status presentation. It does not change RC6 fusion algorithms, sensor drivers, LiDAR thresholds, YOLO/NPU/model loading, TTC, or alert logic.

## What Changed

- Added `scripts/visionguard_operator_ui_rc6.py` as a wrapper around RC6.
- Added `--ui-mode compact/full/debug` at the wrapper layer.
- Added clearer headless operator banners for BASE RISK, FINAL RISK, LiDAR, H30, G60, YOLO, Recording, and Risk Sources.
- Added lab and field helper scripts.

## Safety Boundaries

- G60 no-fix does not participate in risk.
- H30 yaw is display only.
- G60 course is display only.
- H30/G60 alerts default to off.
- G60 cannot detect obstacles and cannot create danger alone.
- H30/G60 missing must not crash the system.
- The current custom model trained status is NO.
- Manual ground truth is NO.
- mAP, precision, and recall are not verified.

## Lab Notes

The laboratory LiDAR DANGER state may come from close environment returns such as desks, hands, cables, mounts, or nearby structures. RC6.1 does not add self-mask logic or alter LiDAR thresholds.

## Field Flow

Before using G60 context outdoors, run G60 fix watch first. UI output is for operation and debugging, not a real performance evaluation.

Recommended order:

1. `scripts/g60_fix_watch.py` outdoors.
2. `scripts/run_rc6_field_record.sh` for display and recording without fusion.
3. Review recordings in `recordings/rc6/`.
4. Only then run explicit fusion tests in controlled conditions.
