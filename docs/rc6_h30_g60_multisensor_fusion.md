# VisionGuard RC6 H30 + G60 Multisensor Fusion

RC6 is a new experimental version. It does not replace RC5, RC2, RC1, or the stable HUD scripts.

## Scope

RC6 adds an optional multisensor path:

- H30 USB IMU pose display, recording, shadow risk, and explicit pitch/roll fusion.
- G60 GNSS display, recording, shadow context, and explicit speed context fusion.
- Unified RC6 CSV recording for H30, G60, LiDAR summary, and final risk fields.

By default, both H30 and G60 are disabled. The RC6 console does not open either serial port unless the corresponding `--enable-*` flag is provided.

## Safety Defaults

- H30 UI, record, shadow risk, and fusion all require explicit parameters.
- G60 UI, record, shadow context, and fusion all require explicit parameters.
- H30 alerts default to off.
- G60 alerts default to off.
- No hardware alert device is controlled by RC6.
- H30/G60 missing or unavailable must not crash the main system.

## H30 Rules

H30 is used for helmet pose context:

- `pitch=euler_raw[0]`
- `roll=euler_raw[1]`
- `yaw=euler_raw[2]`

Only pitch and roll are allowed to participate in explicit H30 fusion. Yaw is display and record only.

H30 fusion is conservative:

- It only runs when `--enable-h30-fusion` is set.
- It uses engineering initial thresholds.
- It is not validated by a labeled safety dataset.

## G60 Rules

G60 is a GNSS/GPS/BeiDou positioning module. It provides location, speed, course, fix state, satellite counts, and antenna status.

G60 does not detect obstacles and cannot create obstacle risk by itself.

G60 no-fix rules:

- Indoor `G60_NO_FIX` is normal.
- No-fix does not affect `risk_score`.
- No-fix cannot trigger WARNING or DANGER.
- `lat/lon/speed/course` only enter context when `fix_valid=True`.

G60 fusion rules:

- G60 fusion requires `--enable-g60-fusion`.
- G60 must have valid fix and acceptable quality.
- Speed context can only slightly amplify an existing base/H30 risk.
- Speed alone cannot create WARNING or DANGER.
- Course is display and record only in RC6.

## Fusion Summary

RC6 combines:

- base risk from the existing LiDAR/YOLO/TTC path,
- optional H30 pitch/roll pose risk,
- optional G60 speed context.

The base risk is always preserved. H30 unavailable does not lower or raise risk. G60 no-fix does not lower or raise risk.

## Current Boundaries

- Current custom model trained = NO.
- Manual ground truth = NO.
- mAP / precision / recall are not verified.
- H30/G60 thresholds are engineering initial values, not validated final safety thresholds.
- G60 needs outdoor first-fix validation before location context should be trusted.
- LiDAR laboratory DANGER can come from close environment returns; RC6 does not add self-mask.

## Recommended Field Flow

Before enabling fusion outdoors:

1. Run `scripts/g60_fix_watch.py` for 120 seconds.
2. Run `scripts/record_g60_gnss_csv.py` for 180 seconds.
3. Run RC6 display + record with no fusion for 120 seconds.
4. Run RC6 shadow context for 120 seconds.
5. Only then run RC6 explicit fusion for controlled tests.

Example display/record no fusion:

```bash
.venv/bin/python scripts/visionguard_final_console_rc6_h30_g60_fusion.py \
  --headless \
  --seconds 120 \
  --yolo-mode off \
  --enable-h30-ui \
  --enable-h30-record \
  --enable-g60-ui \
  --enable-g60-record
```

Example explicit fusion:

```bash
.venv/bin/python scripts/visionguard_final_console_rc6_h30_g60_fusion.py \
  --headless \
  --seconds 120 \
  --yolo-mode off \
  --enable-h30-ui \
  --enable-h30-shadow-risk \
  --enable-h30-fusion \
  --enable-g60-ui \
  --enable-g60-shadow-context \
  --enable-g60-fusion
```
