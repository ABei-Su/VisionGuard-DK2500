# RC2 INT8 Limitations

RC2 quantizes the current COCO baseline teacher model. It does not train a VisionGuard custom model.

Known limits:

- Custom VisionGuard model trained: **NO**
- Manual ground truth: **NO**
- Accuracy loss from INT8 cannot be fully evaluated without labeled validation data.
- RC2 is a performance-side optimization only.
- Future custom model training will require a new quantization pass.
- If NPU INT8 compile fails, RC2 falls back to FP only when fallback is enabled.

Do not claim mAP, precision, or recall for INT8 unless a labeled validation set is created and evaluated.

