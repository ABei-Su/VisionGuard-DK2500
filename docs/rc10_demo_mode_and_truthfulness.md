# RC10 Demo Mode And Truthfulness

RC10 demo mode exists so the full dashboard can be demonstrated indoors without
outdoor GNSS first fix, open-field LiDAR validation, manual labels, or a
dedicated trained model.

Demo mode is simulation only:

- `DEMO_MODE=True`
- `simulated_data=True`
- `not_real_world_validation=True`

Simulated G60 fix is not outdoor first fix. Simulated LiDAR sectors are not
open-field LiDAR validation. Simulated detections are not manual ground truth.

Pseudo labels generated from YOLO are review candidates only. They must not be
called manual labels unless a human reviewer accepts them.

The ML scaffold checks readiness only. It does not train a model and does not
calculate mAP, precision, or recall. If no accepted human labels exist, the
correct status is:

- `TRAINING_READY=False`
- `custom_model_trained=False`
- `MAP_AVAILABLE=False`
- `precision_recall_available=False`

RC10 UI and Web Dashboard display these flags to prevent demo output from being
mistaken for field validation or model evaluation.

