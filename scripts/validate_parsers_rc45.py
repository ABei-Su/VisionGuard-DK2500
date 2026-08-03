#!/usr/bin/env python3
"""Validate H30 and G60 parsers against mock, noise, and partial data."""
from __future__ import annotations
import argparse, json, os, random, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from visionguard.imu_usb.parsers import parse_h30_text, parse_wit55_buffer
from visionguard.imu_usb.h30mini_parser_auto import detect_h30_protocol_details
from visionguard.gps.nmea_parser import parse_nmea_sentence, nmea_checksum_ok

def main():
    p=argparse.ArgumentParser(description='Validate RC4.5 parser robustness.'); p.add_argument('--output-json',default='reports/rc45_parser_validation.json'); p.add_argument('--output-md',default='reports/rc45_parser_validation.md'); args=p.parse_args()
    checks=[]
    h30_lines=(ROOT/'data/mock_serial/h30mini_mock.jsonl').read_text(encoding='utf-8').splitlines()
    h30_ok=sum(1 for line in h30_lines[:40] if parse_h30_text(line))
    checks.append({'name':'h30_json_mock','status':'PASS' if h30_ok>=30 else 'FAIL','message':f'parsed {h30_ok}/40'})
    proto,conf=detect_h30_protocol_details('\n'.join(h30_lines[:3]).encode())
    checks.append({'name':'h30_auto_confidence','status':'PASS' if conf in {'HIGH','MEDIUM'} else 'FAIL','message':f'{proto}/{conf}'})
    noise_ok=True
    for _ in range(50):
        raw=os.urandom(random.randint(1,64))
        try: parse_wit55_buffer(raw); detect_h30_protocol_details(raw)
        except Exception: noise_ok=False; break
    checks.append({'name':'h30_noise_no_crash','status':'PASS' if noise_ok else 'FAIL','message':'random bytes handled'})
    gps_lines=(ROOT/'data/mock_serial/g60_gps_mock.nmea').read_text(encoding='utf-8').splitlines()
    gps_ok=sum(1 for line in gps_lines[:40] if parse_nmea_sentence(line))
    checks.append({'name':'gps_nmea_mock','status':'PASS' if gps_ok>=30 else 'FAIL','message':f'parsed {gps_ok}/40'})
    bad='$GNRMC,000000.00,A,3123.1234,N,12128.5678,E,1.0,1.0,020626,,,A*00'
    checks.append({'name':'gps_bad_checksum_drop','status':'PASS' if not nmea_checksum_ok(bad) and parse_nmea_sentence(bad) is None else 'FAIL','message':'bad checksum rejected'})
    overall='PASS' if all(c['status']=='PASS' for c in checks) else 'FAIL'
    payload={'overall':overall,'checks':checks}; _write(payload,args.output_json,args.output_md); print('RC45_PARSER_VALIDATION='+overall); return 0 if overall=='PASS' else 1

def _write(payload,json_out,md_out):
    jp,mp=ROOT/json_out,ROOT/md_out; jp.parent.mkdir(parents=True,exist_ok=True); jp.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); mp.write_text('# RC4.5 Parser Validation\n\nOverall: **'+payload['overall']+'**\n\n'+'\n'.join(f"- {c['status']} {c['name']}: {c['message']}" for c in payload['checks'])+'\n',encoding='utf-8')
if __name__=='__main__': raise SystemExit(main())
