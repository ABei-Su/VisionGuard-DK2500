# RC4.5 Pre-Hardware Final Polish

RC4.5 is the final software polish before H30 MINI USB IMU and G60 GPS hardware arrive. It does not add new physical hardware and does not replace the stable RC1/RC2/RC3/RC4 entries.

## What RC4.5 Adds

- Polished product-style console entry: `scripts/visionguard_final_console_rc45_polished.py`
- Clearer top status for core sensors, NPU INT8, navigation, voice, and model truth
- Product-oriented risk messages
- Pre-hardware audit, config validation, parser validation, runtime profile, soak test, and documentation claim checks
- Mock H30/G60 flow and real fallback flow

## What RC4.5 Does Not Claim

- H30 MINI real validation is not complete yet.
- G60 GPS real validation is not complete yet.
- Voice protocol is not configured.
- Custom VisionGuard YOLO training is not complete.
- Ground-truth mAP/precision/recall is not available.
