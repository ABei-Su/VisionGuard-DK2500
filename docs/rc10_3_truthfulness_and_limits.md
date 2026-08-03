# RC10.3 Truthfulness and Limits

RC10.3 is a productization and readiness pack. It improves local UI, web UI, readiness checks, reporting, and the read-only voice module bridge. It does not turn unverified work into verified results.

## Truthfulness Flags

RC10.3 reports and displays these flags:

- outdoor G60 first fix: NOT VERIFIED
- outdoor LiDAR open-field validation: NOT VERIFIED
- real dataset collection: not complete unless real non-demo sessions exist
- manual ground truth: NO unless human-accepted labels exist
- custom model trained: NO
- mAP/precision/recall: NOT VERIFIED
- STM32 connected to DK2500: NO
- voice protocol confirmed: NO unless a real protocol is identified
- voice commands sent: NO
- alerts default: OFF

## Demo and Readiness Are Not Validation

Demo mode and readiness scaffolds are allowed for product presentation and workflow preparation. They cannot be used as field validation, manual labels, model training completion, or evaluation proof.

## Future Work To Make Claims Real

To honestly mark the remaining items complete, the project still needs:

- Outdoor G60 first-fix validation with real GNSS coordinates.
- LiDAR open-field validation in a real outdoor/open environment.
- Real dataset collection with non-demo metadata.
- Human annotation and accepted labels.
- Dedicated model training based on real labels.
- Real mAP/precision/recall evaluation against ground truth.
- Voice-module protocol documentation or a confirmed readable protocol before any control integration.
- STM32 alert integration only after the hardware is connected to DK2500 and tested.

Until then, RC10.3 keeps all unverified items explicitly labeled as not verified.
