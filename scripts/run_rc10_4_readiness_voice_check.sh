#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."
mkdir -p logs/rc10_4 reports/rc10_4
STATUS=0

.venv/bin/python scripts/visionguard_rc10_4_readiness_check.py | tee logs/rc10_4/readiness_check.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

.venv/bin/python scripts/visionguard_rc10_4_voice_probe.py \
  --port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 \
  --seconds 5 \
  --read-only \
  | tee logs/rc10_4/voice_probe.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

.venv/bin/python scripts/visionguard_rc10_4_status_report.py \
  --out-md reports/rc10_4/rc10_4_status_report.md \
  --out-json reports/rc10_4/rc10_4_status_report.json \
  | tee logs/rc10_4/status_report.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

if [ "$STATUS" -eq 0 ]; then
  echo "RC10_4_READINESS_VOICE_PASS"
else
  echo "RC10_4_READINESS_VOICE_FAIL"
fi
exit "$STATUS"
