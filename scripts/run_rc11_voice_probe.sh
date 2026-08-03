#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc11 reports/rc11
.venv/bin/python scripts/visionguard_rc11_voice_probe.py --port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 --seconds 5 --read-only | tee logs/rc11/voice_probe.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -eq 0 ]; then echo RC11_VOICE_PROBE_PASS; else echo RC11_VOICE_PROBE_FAIL; fi
exit "$CODE"
