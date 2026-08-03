#!/usr/bin/env python3
"""Audit VisionGuard pre-hardware readiness without modifying files."""
from __future__ import annotations

import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    'scripts/visionguard_final_console_rc1.py', 'scripts/visionguard_final_console_rc2_int8.py',
    'scripts/visionguard_final_console_rc3_imu.py', 'scripts/visionguard_final_console_rc4_usb_nav.py',
    'scripts/visionguard_final_console_rc45_polished.py',
    'models/yolov8n_openvino_model/yolov8n.xml', 'models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml',
    'configs/visionguard_rc4_usb_nav.yaml', 'configs/h30mini_usb_imu.yaml', 'configs/g60_usb_gps.yaml', 'configs/usb_device_roles.yaml',
    'data/demo_recordings', 'data/mock_serial', 'data/serial_captures', 'reports'
]
CLAIM_PATTERNS = [
    (re.compile(r'custom\s+model\s+(trained|complete|completed)\s*[:=]?\s*(yes|true|done)?', re.I), 'Custom model training must not be claimed complete.'),
    (re.compile(r'h30.*(real verified|实机.*完成)', re.I), 'H30 real verification is not complete yet.'),
    (re.compile(r'g60.*(real verified|实机.*完成)', re.I), 'G60 real verification is not complete yet.'),
    (re.compile(r'voice recognition completed|语音识别.*完成', re.I), 'Voice recognition is not complete.'),
    (re.compile(r'\bmAP\b.*verified|precision.*recall.*verified', re.I), 'Ground-truth metrics are not verified.'),
    (re.compile(r'100%\s+safe|fully autonomous certified safety', re.I), 'Do not overclaim safety.'),
]

NEGATIVE_CONTEXT = re.compile(r'\b(no|not|without|pending|cannot|do not|don\'t|未|没有|不要|不可)\b|not yet|not trained|not completed|does not claim|only when|ground[- ]truth.*require', re.I)

def main() -> int:
    parser = argparse.ArgumentParser(description='Audit VisionGuard pre-hardware readiness.')
    parser.add_argument('--output-json', default='reports/pre_hw_audit_report.json')
    parser.add_argument('--output-md', default='reports/pre_hw_audit_report.md')
    args = parser.parse_args()
    findings = []
    for rel in REQUIRED:
        p = ROOT / rel
        level = 'OK' if p.exists() else 'ACTION_NEEDED'
        findings.append({'level': level, 'check': 'exists', 'path': rel, 'message': 'present' if p.exists() else 'missing'})
    export_dir = Path('/home/su/visionguard_exports')
    findings.append({'level': 'OK' if export_dir.exists() else 'WARNING', 'check': 'export_dir', 'path': str(export_dir), 'message': 'present' if export_dir.exists() else 'missing; create before export'})
    for p in sorted((ROOT / 'scripts').glob('*.sh')) + sorted((ROOT / 'scripts').glob('*.py')):
        txt = _read(p)
        if p.name != 'audit_visionguard_pre_hw.py' and ('/home/su/桌面/visionguard_' in txt or ('桌面/visionguard_rc' in txt and 'visionguard_exports' not in txt)):
            findings.append({'level': 'WARNING', 'check': 'desktop_export', 'path': str(p.relative_to(ROOT)), 'message': 'possible Desktop export path; do not auto-change old scripts'})
        if re.search(r'(--usb-imu-port\s+/dev/ttyUSB[12]|--gps-port\s+/dev/ttyUSB[12])', txt):
            findings.append({'level': 'WARNING', 'check': 'hardcoded_nav_port', 'path': str(p.relative_to(ROOT)), 'message': 'hardcoded IMU/GPS ttyUSB1/2 found'})
        if 'cv2.imshow' in txt and 'DISPLAY' not in txt and 'headless' not in txt:
            findings.append({'level': 'WARNING', 'check': 'display_guard', 'path': str(p.relative_to(ROOT)), 'message': 'imshow without obvious headless guard'})
    for p in sorted((ROOT / 'docs').glob('*.md')):
        txt = _read(p)
        lines = txt.splitlines()
        for pattern, msg in CLAIM_PATTERNS:
            for line_no, line in enumerate(lines, 1):
                if not pattern.search(line):
                    continue
                context = ' '.join(lines[max(0, line_no - 6):min(len(lines), line_no + 2)])
                if NEGATIVE_CONTEXT.search(context):
                    continue
                findings.append({'level': 'WARNING', 'check': 'doc_claim', 'path': str(p.relative_to(ROOT)), 'message': msg})
    for rel in ('data/mock_serial/h30mini_mock.jsonl', 'data/mock_serial/g60_gps_mock.nmea'):
        p = ROOT / rel
        findings.append({'level': 'OK' if p.exists() and p.stat().st_size > 0 else 'ACTION_NEEDED', 'check': 'mock_data', 'path': rel, 'message': 'usable' if p.exists() and p.stat().st_size > 0 else 'missing/empty'})
    overall = 'PASS_WITH_WARNINGS' if any(f['level'] in {'WARNING','ACTION_NEEDED'} for f in findings) else 'PASS'
    payload = {'overall': overall, 'findings': findings}
    _write_reports(payload, args.output_json, args.output_md, 'Pre-Hardware Audit Report')
    print('PRE_HW_AUDIT=' + overall)
    return 0


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8', errors='replace')
    except Exception:
        return ''


def _write_reports(payload: dict, json_out: str, md_out: str, title: str) -> None:
    jp, mp = ROOT/json_out, ROOT/md_out
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    lines = [f'# {title}', '', f"Overall: **{payload['overall']}**", '', '## Findings']
    for f in payload['findings']:
        lines.append(f"- **{f['level']}** `{f['check']}` `{f.get('path','')}`: {f['message']}")
    mp.write_text('\n'.join(lines)+'\n', encoding='utf-8')

if __name__ == '__main__':
    raise SystemExit(main())
