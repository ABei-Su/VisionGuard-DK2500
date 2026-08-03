# V4 Limitations And Next Steps

V4 reduces manual work but does not remove the need for data quality control.

## Limitations

- pseudo labels can be wrong
- no-label metrics cannot prove precision/recall
- COCO teacher cannot create new domain classes
- NNCF calibration does not validate detection accuracy
- custom model training is still `NOT YET`

## Recommended Next Steps

1. Capture 8 scene groups with front/left/right coverage.
2. Generate pseudo labels.
3. Filter with temporal and LiDAR consistency.
4. Manually review a small high-value subset.
5. Train on GPU PC.
6. Export OpenVINO IR.
7. Run NNCF INT8 PTQ with calibration images.
8. Benchmark CPU/NPU.
9. Replay sessions and generate reports.

High-quality专用类别仍建议少量人工复核，尤其是 `opening_door`、`e_bike`、`scooter`、遮挡和夜间样本。

