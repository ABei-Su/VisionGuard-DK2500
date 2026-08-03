#!/usr/bin/env python3
"""Stress RC4.5 serial discovery repeatedly and verify LiDAR role remains protected."""
from __future__ import annotations
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from visionguard.usb.serial_device_discovery import discover_serial_devices,infer_device_roles

def main():
    p=argparse.ArgumentParser(description='Stress serial discovery without opening data streams.'); p.add_argument('--iterations',type=int,default=20); p.add_argument('--output-json',default='reports/rc45_serial_discovery_stress.json'); p.add_argument('--output-md',default='reports/rc45_serial_discovery_stress.md'); args=p.parse_args()
    rows=[]; ok=True
    for i in range(args.iterations):
        before=_fd_count(); devices=discover_serial_devices(); roles=infer_device_roles(devices); after=_fd_count(); lidar=[r for r in roles if r.role.value=='LIDAR']
        rows.append({'iteration':i,'devices':[d.to_dict() for d in devices],'roles':[r.to_dict() for r in roles],'fd_before':before,'fd_after':after,'lidar_roles':len(lidar)})
        if not lidar or after-before>2: ok=False
        time.sleep(0.02)
    payload={'overall':'PASS' if ok else 'FAIL','iterations':args.iterations,'runs':rows}; _write(payload,args.output_json,args.output_md); print('RC45_SERIAL_STRESS='+payload['overall']); return 0 if ok else 1

def _fd_count():
    try: return len(list(Path('/proc/self/fd').iterdir()))
    except Exception: return -1

def _write(payload,json_out,md_out):
    jp,mp=ROOT/json_out,ROOT/md_out; jp.parent.mkdir(parents=True,exist_ok=True); jp.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); mp.write_text(f"# RC4.5 Serial Discovery Stress\n\nOverall: **{payload['overall']}**\n\nIterations: {payload['iterations']}\n",encoding='utf-8')
if __name__=='__main__': raise SystemExit(main())
