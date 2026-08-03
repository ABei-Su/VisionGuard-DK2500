#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Probe RC4 USB serial roles and write reports/rc4_usb_roles.*"
  echo "Usage: bash scripts/probe_usb_roles_rc4.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
LSUSB="$(lsusb 2>&1)"
LSUSBT="$(lsusb -t 2>&1)"
SERIAL_BY_ID="$(ls -l /dev/serial/by-id 2>&1)"
PORTS="$(.venv/bin/python -m serial.tools.list_ports -v 2>&1)"
.venv/bin/python - <<'PYROLE'
from pathlib import Path
import sys
sys.path.insert(0, str(Path('src').resolve()))
from visionguard.usb.serial_device_discovery import discover_serial_devices, infer_device_roles, write_role_reports
from visionguard.usb.usb_topology import collect_usb_topology

devices = discover_serial_devices()
roles = infer_device_roles(devices)
topo = collect_usb_topology().to_dict()
write_role_reports('reports/rc4_usb_roles.json', 'reports/rc4_usb_roles.md', devices, roles, extra=topo)
print('RC4_USB_ROLE_REPORT=reports/rc4_usb_roles.json')
PYROLE
{
  echo
  echo "## Raw lsusb"
  echo '```text'
  echo "$LSUSB"
  echo '```'
  echo
  echo "## Raw lsusb -t"
  echo '```text'
  echo "$LSUSBT"
  echo '```'
  echo
  echo "## /dev/serial/by-id"
  echo '```text'
  echo "$SERIAL_BY_ID"
  echo '```'
  echo
  echo "## serial.tools.list_ports"
  echo '```text'
  echo "$PORTS"
  echo '```'
} >> reports/rc4_usb_roles.md
cat reports/rc4_usb_roles.md
exit 0
