#!/usr/bin/env python3
"""Validate RC4/RC4.5 configs without requiring PyYAML."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ['configs/visionguard_rc4_usb_nav.yaml','configs/h30mini_usb_imu.yaml','configs/g60_usb_gps.yaml','configs/usb_device_roles.yaml','configs/risk_fusion_rc45.yaml']

def main() -> int:
    p=argparse.ArgumentParser(description='Validate RC4.5 config files.'); p.add_argument('--output-json',default='reports/rc45_config_validation.json'); p.add_argument('--output-md',default='reports/rc45_config_validation.md'); args=p.parse_args()
    checks=[]
    for rel in REQUIRED:
        path=ROOT/rel; txt=path.read_text(encoding='utf-8',errors='replace') if path.exists() else ''
        checks.append({'name':rel,'status':'PASS' if path.exists() and txt.strip() else 'FAIL','message':'present' if txt.strip() else 'missing/empty'})
    h30=(ROOT/'configs/h30mini_usb_imu.yaml').read_text(encoding='utf-8',errors='replace') if (ROOT/'configs/h30mini_usb_imu.yaml').exists() else ''
    gps=(ROOT/'configs/g60_usb_gps.yaml').read_text(encoding='utf-8',errors='replace') if (ROOT/'configs/g60_usb_gps.yaml').exists() else ''
    for baud in ['115200','921600','460800','230400','9600']:
        checks.append({'name':'h30_baud_'+baud,'status':'PASS' if baud in h30 else 'FAIL','message':'required H30 baud candidate'})
    for baud in ['9600','38400','115200','230400']:
        checks.append({'name':'gps_baud_'+baud,'status':'PASS' if baud in gps else 'FAIL','message':'required GPS baud candidate'})
    risk=(ROOT/'configs/risk_fusion_rc45.yaml').read_text(encoding='utf-8',errors='replace') if (ROOT/'configs/risk_fusion_rc45.yaml').exists() else ''
    vals={k:int(v) for k,v in re.findall(r'^(critical_mm|danger_mm|warn_mm):\s*(\d+)',risk,re.M)}
    checks.append({'name':'risk_threshold_order','status':'PASS' if vals.get('critical_mm',999)<vals.get('danger_mm',0)<vals.get('warn_mm',0) else 'FAIL','message':str(vals)})
    for rel in ['data/mock_serial/h30mini_mock.jsonl','data/mock_serial/g60_gps_mock.nmea']:
        checks.append({'name':rel,'status':'PASS' if (ROOT/rel).exists() else 'FAIL','message':'mock data exists'})
    bad=[]
    for rel in REQUIRED:
        txt=(ROOT/rel).read_text(encoding='utf-8',errors='replace') if (ROOT/rel).exists() else ''
        if '/home/su/桌面' in txt and 'visionguard' not in txt:
            bad.append(rel)
    checks.append({'name':'desktop_output_paths','status':'PASS' if not bad else 'WARN','message':','.join(bad) or 'none'})
    overall='PASS' if all(c['status'] in {'PASS','WARN'} for c in checks) else 'FAIL'
    payload={'overall':overall,'checks':checks}; _write(payload,args.output_json,args.output_md); print('RC45_CONFIG_VALIDATION='+overall); return 0 if overall!='FAIL' else 1

def _write(payload,json_out,md_out):
    jp,mp=ROOT/json_out,ROOT/md_out; jp.parent.mkdir(parents=True,exist_ok=True); jp.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); mp.write_text('# RC4.5 Config Validation\n\nOverall: **'+payload['overall']+'**\n\n'+'\n'.join(f"- {c['status']} {c['name']}: {c['message']}" for c in payload['checks'])+'\n',encoding='utf-8')
if __name__=='__main__': raise SystemExit(main())
