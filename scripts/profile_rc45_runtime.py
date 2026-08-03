#!/usr/bin/env python3
"""Profile RC4.5 mock runtime by running the headless console and summarizing metrics."""
from __future__ import annotations
import argparse,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description='Profile RC4.5 headless mock runtime.'); p.add_argument('--seconds',type=float,default=30.0); p.add_argument('--output-json',default='reports/rc45_runtime_profile.json'); p.add_argument('--output-md',default='reports/rc45_runtime_profile.md'); args=p.parse_args()
    metrics=ROOT/'reports/rc45_profile_metrics.jsonl'; log=ROOT/'reports/rc45_runtime_profile_console.log'
    cmd=['.venv/bin/python','scripts/visionguard_final_console_rc45_polished.py','--headless','--seconds',str(args.seconds),'--yolo-mode','auto','--yolo-cameras','all','--yolo-device','NPU','--auto-device','--class-profile','riding','--prefer-int8','--usb-imu-enable','--usb-imu-mock','--gps-enable','--gps-mock','--voice-probe','--metrics-path',str(metrics.relative_to(ROOT))]
    start=time.monotonic(); proc=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=args.seconds+45); elapsed=time.monotonic()-start
    log.write_text((proc.stdout or '')+'\n'+(proc.stderr or ''),encoding='utf-8')
    rows=[]
    if metrics.exists():
        for line in metrics.read_text(encoding='utf-8',errors='replace').splitlines():
            try: rows.append(json.loads(line))
            except Exception: pass
    def avg(key):
        vals=[float(r.get(key) or 0) for r in rows]
        return sum(vals)/len(vals) if vals else 0.0
    payload={'overall':'PASS' if proc.returncode==0 and rows else 'FAIL','exit_code':proc.returncode,'elapsed_s':elapsed,'metric_rows':len(rows),'avg_front_fps':avg('front_fps'),'avg_left_fps':avg('left_fps'),'avg_right_fps':avg('right_fps'),'avg_yolo_fps':avg('yolo_fps'),'avg_lidar_packets':avg('lidar_packets'),'avg_lidar_points':avg('lidar_points'),'imu_connected_any':any(r.get('imu_connected') for r in rows),'gps_fix_any':any(r.get('gps_fix') for r in rows)}
    _write(payload,args.output_json,args.output_md); print('RC45_PROFILE='+payload['overall']); return 0 if payload['overall']=='PASS' else 1

def _write(payload,json_out,md_out):
    jp,mp=ROOT/json_out,ROOT/md_out; jp.parent.mkdir(parents=True,exist_ok=True); jp.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); mp.write_text('# RC4.5 Runtime Profile\n\nOverall: **'+payload['overall']+'**\n\n'+'\n'.join(f'- {k}: {v}' for k,v in payload.items())+'\n',encoding='utf-8')
if __name__=='__main__': raise SystemExit(main())
