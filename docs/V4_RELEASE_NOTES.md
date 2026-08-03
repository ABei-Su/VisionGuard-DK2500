# VisionGuard V4 Release Notes

## Added

- Final Console V4 NPU-first wrapper
- no-manual-label pseudo-label pipeline
- pseudo-label filtering
- YOLO pseudo dataset builder
- NNCF calibration set builder
- NNCF quantization entry with safe `NNCF_NOT_INSTALLED` handling
- no-label replay/evaluation scripts
- V4 run/record/package shell scripts

## Completed

- four-hardware engineering demo remains intact
- NPU path is supported with CPU fallback
- COCO teacher pseudo-label generation is implemented
- pseudo dataset and calibration dataset generation are implemented

## Not Completed

- no custom VisionGuard model has been truly trained
- no human-reviewed ground truth exists
- custom classes such as opening_door/e_bike/scooter are not learned by the COCO teacher

## Current Model

`COCO BASELINE TEACHER`

## Next Steps

- collect more scene diversity
- review a small subset of pseudo labels manually
- train on a GPU PC
- export OpenVINO IR
- run NNCF INT8 PTQ and benchmark NPU

