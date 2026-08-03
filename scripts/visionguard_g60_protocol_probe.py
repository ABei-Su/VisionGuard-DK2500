#!/usr/bin/env python3
"""Read-only G60 NMEA0183 protocol probe."""
from __future__ import annotations

import argparse, json, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

try:
    import serial  # type: ignore
except Exception:
    serial = None  # type: ignore

from visionguard.sensors.g60_nmea import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, initial_g60_state, parse_nmea_line, update_g60_state


def main() -> int:
    ap = argparse.ArgumentParser(description='Read-only G60 NMEA0183 probe')
    ap.add_argument('--port', default=DEFAULT_G60_PORT)
    ap.add_argument('--baud', type=int, default=DEFAULT_G60_BAUD)
    ap.add_argument('--seconds', type=float, default=10.0)
    args = ap.parse_args()
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_dir = ROOT / 'reports' / 'g60' / 'protocol_probe'
    log_dir = ROOT / 'logs' / 'g60'
    report_dir.mkdir(parents=True, exist_ok=True); log_dir.mkdir(parents=True, exist_ok=True)
    state = initial_g60_state(); state.update({'port': args.port, 'baud': args.baud, 'read_only': True})
    raw_lines=[]; parsed=[]; status='WARN'; reason='NO_DATA'
    if serial is None:
        reason='PYSERIAL_UNAVAILABLE'
    elif not Path(args.port).exists():
        reason='PORT_NOT_FOUND'
    else:
        try:
            ser = serial.Serial(args.port, args.baud, timeout=0.4, write_timeout=0)
            start=time.monotonic()
            try:
                while time.monotonic()-start < max(0.1,args.seconds):
                    raw = ser.readline()
                    if not raw:
                        continue
                    text = raw.decode('ascii', errors='ignore').strip()
                    raw_lines.append(text)
                    p = parse_nmea_line(text)
                    parsed.append(p)
                    state = update_g60_state(state, p)
            finally:
                ser.close()
            status='PASS' if state.get('nmea_online') else 'WARN'
            reason='NMEA_ONLINE' if state.get('nmea_online') else 'NO_NMEA_SENTENCES'
        except Exception as exc:
            reason=f'SERIAL_OPEN_OR_READ_FAILED: {exc}'
    counts = dict(state.get('sentence_counts') or {})
    payload={
        'timestamp': ts,
        'status': status,
        'reason': reason,
        'read_only': True,
        'commands_sent': False,
        'serial_write_enabled': False,
        'port': args.port,
        'baud': args.baud,
        'protocol': 'NMEA0183',
        'serial_params': '9600 8N1',
        'sentence_counts': counts,
        'last_sentences': state.get('last_sentences', {}),
        'g60_state': state,
        'fix_valid': state.get('fix_valid'),
        'truth_label': state.get('truth_label'),
        'satellites_used': state.get('satellites_used'),
        'satellites_visible': state.get('satellites_visible'),
        'hdop': state.get('hdop'),
        'antenna_status': state.get('antenna_status'),
        'course_display_only': True,
        'indoor_no_fix_is_ok': True,
        'no_fake_lat_lon': True,
        'raw_preview': raw_lines[:50],
    }
    json_path=report_dir/f'g60_protocol_probe_{ts}.json'; md_path=report_dir/f'g60_protocol_probe_{ts}.md'; log_path=log_dir/f'g60_protocol_probe_{ts}.txt'
    json_path.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# G60 Protocol Probe','',f'- timestamp: `{ts}`',f'- status: `{status}`',f'- reason: `{reason}`',f'- port: `{args.port}`',f'- baud: `{args.baud}`','- mode: `read-only`','- commands_sent: `False`','', '## Summary', f"- fix_valid: `{state.get('fix_valid')}`", f"- truth_label: `{state.get('truth_label')}`", f"- satellites_used: `{state.get('satellites_used')}`", f"- satellites_visible: `{state.get('satellites_visible')}`", f"- hdop: `{state.get('hdop')}`", f"- antenna_status: `{state.get('antenna_status')}`", '', '## Sentence Counts', '']
    lines += [f'- {k}: `{v}`' for k,v in sorted(counts.items())] or ['- none']
    lines += ['', '## Truthfulness', '- no-fix no-risk: `True`', '- no fake lat/lon: `True`', '- course display only: `True`', '- no PCAS/CASIC commands sent: `True`']
    md_path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    log_path.write_text('\n'.join(raw_lines) if raw_lines else reason,encoding='utf-8')
    print(f'g60_protocol_probe_json={json_path}')
    print(f'g60_protocol_probe_md={md_path}')
    print(f'g60_protocol_probe_log={log_path}')
    print(f'G60_PROTOCOL_PROBE_{status}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
