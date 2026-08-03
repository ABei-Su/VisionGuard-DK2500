# RC4 Final Summary For Intel Cup

RC2 completed three-camera + LiDAR + OpenVINO NPU INT8 inference. RC4 prepares the next navigation extension using finished USB modules: H30 MINI USB IMU and G60 USB GPS.

## Completed In RC4

- USB serial role discovery without relying on ttyUSB numbering.
- H30 MINI driver framework with JSON, CSV, WIT 0x55, wheeltec text, and raw fallback.
- G60 GPS driver with NMEA GGA/RMC/VTG/GSA/GSV support.
- Mock H30/G60 data for acceptance before hardware arrives.
- RC4 console overlay for IMU, GPS, navigation state, and USB roles.
- Headless logs, MP4 recording, screenshot, acceptance, and export package.

## Honest Boundary

H30/G60 hardware is not yet physically verified. RC4 is software-ready. Real protocol and installation orientation must be confirmed after the devices arrive. The current YOLO INT8 model remains COCO baseline, not a custom VisionGuard model.
