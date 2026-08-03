# RC9 Indoor Completion Pack

RC9 is the indoor software completion pack for VisionGuard. It fills in tools for calibration, dataset capture, pseudo-label review, YOLO-format export, stability monitoring, health watchdog, read-only voice module probing, and status reporting.

RC9 does not include outdoor validation. It does not include DK-2500 to STM32 alert hardware integration.

## Safety Boundaries

- Calibration is display/analysis layer only. It does not modify raw sensor data, LiDAR parsing, risk thresholds, TTC, or fusion.
- G60 no-fix indoors is normal and is not a failure.
- G60 no-fix does not participate in risk.
- H30 yaw is display-only.
- G60 course is display-only.
- Alerts default to OFF.
- Voice module probing is read-only. RC9 does not control the voice module.
- STM32 alert hardware is not connected to DK-2500 in this stage.

## Dataset Boundaries

Dataset capture saves images and sensor metadata. It is not manual ground truth.

If YOLO detections are saved, they are pseudo labels from the current COCO baseline teacher. Pseudo labels must not be described as verified manual labels.

YOLO export creates a training-ready folder structure. It does not train a model and does not prove model accuracy.

## Truthful Claims

- Custom model trained = NO
- Manual ground truth = NO unless a human explicitly accepts labels
- mAP / precision / recall = NOT VERIFIED
- Outdoor G60 first fix = NOT VERIFIED
- Outdoor LiDAR open-field validation = NOT VERIFIED

## Next Steps

Outdoor first fix, LiDAR open-field validation, real data collection, human label review, dedicated model training, accuracy evaluation, and STM32 alert integration remain future work.
