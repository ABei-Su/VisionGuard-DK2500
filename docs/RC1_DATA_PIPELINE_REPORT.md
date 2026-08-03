# RC1 Data Pipeline Report

RC1 keeps the V4 no-manual-label pipeline.

Directories:

- `dataset/raw_v4`: three-camera images and LiDAR JSON
- `dataset/pseudo_v4`: automatic teacher pseudo labels
- `dataset/pseudo_v4_filtered`: temporal and LiDAR-consistency filtered pseudo labels
- `dataset/yolo_pseudo_v4`: YOLO-format pseudo dataset
- `dataset/calibration_v4`: NNCF calibration images

Smoke-test note:

If `accepted=0`, it means the smoke scene did not contain accepted riding-safety objects at the configured confidence and quality thresholds. It is not a pipeline failure.

Next data scenes:

- person crossing front
- bicycle / motorcycle front
- car approaching side
- left blind-zone approach
- right blind-zone approach
- clutter scene to validate blocked-class filtering

Pseudo labels are not manual ground truth.

