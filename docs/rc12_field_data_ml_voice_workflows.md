# RC12 Field / Data / ML / Voice Workflows

## Field readiness

RC12 checks whether real outdoor G60 first-fix evidence and LiDAR open-field
evidence exist. If they do not exist, the status is `NOT_VERIFIED`, not a
software failure.

## Dataset and annotation readiness

Dataset sessions, demo sessions, frames, detections, and `labels_review.csv`
files are counted separately. Demo sessions do not count as real field data.
Pseudo labels do not count as manual ground truth.

Annotation is ready only when human-reviewed labels are accepted.

## Training and evaluation readiness

Training readiness requires manual ground truth and a real train/val split.
Evaluation readiness requires ground truth, predictions, and an evaluation
report. Without those, RC12 reports:

- `TRAINING_READY=False`
- `custom_model_trained=False`
- `MAP_AVAILABLE=False`
- `precision_recall_available=False`
- `reason=NO_GROUND_TRUTH`

RC12 does not train a custom model and does not claim mAP/precision/recall.

## Voice workbench

The AI voice USB module is treated as a read-only protocol workbench:

- USB candidate is checked by by-id path.
- Multiple baud rates may be read.
- No bytes are written.
- Protocol remains unconfirmed unless a known frame format or protocol
  document is available.
- Voice playback, control, and alert output remain disabled.

