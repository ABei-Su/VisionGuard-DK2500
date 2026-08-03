# LiDAR Debug Overlay for G3 HUD

This debug overlay is available in `scripts/visionguard_hud_threecam_lidar_yolo_h30_overlay.py` with:

```bash
--show-lidar-debug
```

It is display-only. It does not modify the T-mini Plus LiDAR driver, risk fusion, alert logic, TTC, YOLO, NPU, camera mapping, thresholds, or H30 behavior.

Displayed fields:

- `lidar_packets`
- `lidar_points`
- `nearest_mm`
- `front_mm`
- `left_mm`
- `right_mm`
- `back_mm`
- `closest_angle_deg` from `LidarSectorSummary.nearest_angle_deg` or current point history if available
- `closest_sector` from `nearest_zone` or a display-only angle bucket
- `danger_threshold_mm`
- `warning_threshold_mm`
- `near_point_count`, counted from current display history at `distance <= warn_mm`
- `red_point_count`, counted from current display history at `distance <= danger_mm`

The counts are for operator diagnosis only. They do not change SAFE / WARNING / DANGER decisions.

H30 remains display-only:

```text
DISPLAY ONLY | FUSION OFF | ALERT OFF
```
