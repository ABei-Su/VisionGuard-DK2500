# RC12 Truthfulness And Demo Policy

RC12 improves product presentation without changing the evidence boundary.

Allowed:

- Show live/replay/demo dashboards.
- Show readiness workflows and checklists.
- Show demo scenarios as simulated data.
- Show pseudo-label and ML scaffolds.
- Show voice USB read-only status.

Not allowed:

- Claim outdoor G60 first fix without a real outdoor test.
- Claim LiDAR open-field validation without real open-field evidence.
- Treat pseudo labels as manual ground truth.
- Claim a custom YOLO model was trained.
- Claim mAP/precision/recall was verified.
- Send commands to the voice module before protocol confirmation.
- Enable alerts or control STM32.

RC12 keeps these truth flags visible in UI, Web, APIs, and reports.

