# RC7.3 Visual QA Fix

RC7.3 is a UI-only visual QA pass for the RC7 Multi-View Console. It fixes header overlap, footer density, font hierarchy, H30 horizon clipping, replay placeholders, GNSS no-fix presentation, flow diagram readability, and long-path display.

## Scope

Changed only OpenCV UI rendering and documentation. RC7.3 does not change RC6/RC7 fusion rules, sensor drivers, LiDAR thresholds, YOLO/NPU/model loading, TTC, alerts, camera mapping, H30/G60 protocol readers, or recording semantics.

## Visual Fixes

- Header now separates brand, page title, and BASE/FINAL/REC status cluster.
- Footer is a compact navigation bar.
- Larger fonts and thicker primary status text.
- H30 attitude horizon draws inside its card only.
- Cameras replay mode uses a professional no-video placeholder.
- LiDAR replay mode keeps a radar-style sector summary when point cloud samples are absent.
- G60 no-fix is shown as a normal waiting-for-fix GNSS state.
- Fusion page uses a clearer node flow.
- Recording and Health pages display basename/short paths to avoid non-ASCII path rendering problems.

## Safety Boundaries

- G60 no-fix does not participate in risk.
- H30 yaw is display only.
- G60 course is display only.
- Alerts default to off.
- Current custom model trained = NO.
- Manual ground truth = NO.
- mAP / precision / recall are not verified.
