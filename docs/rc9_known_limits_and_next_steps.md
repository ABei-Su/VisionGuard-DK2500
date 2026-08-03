# RC9 Known Limits And Next Steps

## Known Limits

- Outdoor G60 first fix not verified.
- Outdoor LiDAR open-field validation not verified.
- Dedicated VisionGuard model not trained.
- mAP / precision / recall not verified.
- STM32 alert integration not connected to DK-2500.
- Voice module protocol unknown.
- Long-term endurance still needs optional 10 / 30 / 60 minute runs.
- Current camera FPS may be lower after replug and should be monitored.
- `VIDIOC_QBUF Bad file descriptor` during exit is treated as a camera release warning when `main_flow_ok=True`.

## Next Steps

1. Run outdoor G60 first-fix watch.
2. Record open-field LiDAR and multisensor sessions.
3. Collect representative riding scenarios.
4. Review labels manually.
5. Train a dedicated model only after reviewed labels are ready.
6. Evaluate with real ground truth before claiming mAP / precision / recall.
7. Connect and test STM32 alert hardware in a later stage.
