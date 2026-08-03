#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Probe Stage 4A USB topology and write reports/stage4a_usb_probe.*"
  echo "Usage: bash scripts/probe_usb_peripherals_stage4a.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
LSUSB="$(lsusb 2>&1)"
LSUSBT="$(lsusb -t 2>&1)"
SERIAL_BY_ID="$(ls -l /dev/serial/by-id 2>&1)"
TTYS="$(ls -l /dev/ttyUSB* /dev/ttyACM* 2>&1)"
PORTS="$(.venv/bin/python -m serial.tools.list_ports -v 2>&1)"
MD="reports/stage4a_usb_probe.md"
JSON="reports/stage4a_usb_probe.json"
{
  echo "# Stage 4A USB Peripheral Probe"
  echo
  echo "Expected topology: rear_left/rear_right/LiDAR/voice module on USB Hub; ESP32 on independent USB; front_main remains /dev/video0."
  echo
  echo "## lsusb"
  echo '```text'
  echo "$LSUSB"
  echo '```'
  echo
  echo "## lsusb -t"
  echo '```text'
  echo "$LSUSBT"
  echo '```'
  echo
  echo "## /dev/serial/by-id"
  echo '```text'
  echo "$SERIAL_BY_ID"
  echo '```'
  echo
  echo "## tty nodes"
  echo '```text'
  echo "$TTYS"
  echo '```'
  echo
  echo "## serial.tools.list_ports"
  echo '```text'
  echo "$PORTS"
  echo '```'
  echo
  echo "## Notes"
  echo
  echo "- LiDAR remains expected on /dev/ttyUSB0 and should not be treated as ESP32."
  echo "- ESP32 must be confirmed by PING/INFO handshake, not by tty number alone."
  echo "- Voice USB protocol is not implemented in Stage 4A."
} > "$MD"
TMP="reports/stage4a_usb_probe_raw.txt"
{
  echo "---LSUSB---"
  echo "$LSUSB"
  echo "---LSUSBT---"
  echo "$LSUSBT"
  echo "---SERIAL_BY_ID---"
  echo "$SERIAL_BY_ID"
  echo "---TTYS---"
  echo "$TTYS"
  echo "---PORTS---"
  echo "$PORTS"
} > "$TMP"
python3 - "$JSON" "$TMP" <<'PYJSON'
import json, sys
from pathlib import Path
json_path = Path(sys.argv[1])
text = Path(sys.argv[2]).read_text(encoding='utf-8', errors='replace')
def section(name, next_name=None):
    marker = f"---{name}---"
    if marker not in text:
        return ""
    part = text.split(marker, 1)[1]
    if next_name:
        part = part.split(f"---{next_name}---", 1)[0]
    return part.strip()
payload = {
    "stage": "4A",
    "expected_topology": {
        "hub": ["rear_left /dev/video2", "rear_right /dev/video4", "T-mini Plus LiDAR /dev/ttyUSB0", "voice USB module"],
        "independent_usb": ["ESP32-WROOM BNO080 bridge"],
        "front_main": "/dev/video0",
    },
    "lsusb": section('LSUSB', 'LSUSBT'),
    "lsusb_t": section('LSUSBT', 'SERIAL_BY_ID'),
    "serial_by_id": section('SERIAL_BY_ID', 'TTYS'),
    "tty_nodes": section('TTYS', 'PORTS'),
    "serial_ports": section('PORTS'),
    "warnings": ["ESP32 must be confirmed by PING/INFO handshake", "Voice USB protocol not implemented in Stage 4A"],
}
json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
PYJSON
printf '%s\n' "$LSUSB"
printf '%s\n' "$LSUSBT"
echo "USB_PROBE_MD=$MD"
echo "USB_PROBE_JSON=$JSON"
exit 0
