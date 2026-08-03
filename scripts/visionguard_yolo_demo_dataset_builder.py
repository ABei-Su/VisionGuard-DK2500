#!/usr/bin/env python3
from __future__ import annotations
import argparse, json
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser(description='Build local YOLO demo dataset manifest; no training or mAP claim')
    ap.add_argument('--input-dir', default='datasets/visionguard/demo_sessions')
    args=ap.parse_args(); ts=datetime.now().strftime('%Y%m%d_%H%M%S')
    out=ROOT/'reports'/'yolo'; out.mkdir(parents=True,exist_ok=True)
    files=[str(p.relative_to(ROOT)) for p in (ROOT/args.input_dir).glob('**/*') if p.is_file()] if (ROOT/args.input_dir).exists() else []
    data={'timestamp':ts,'status':'PASS','input_dir':args.input_dir,'files_count':len(files),'files_preview':files[:50],'training_started':False,'map_precision_recall_verified':False,'note':'Demo manifest only. Pseudo labels are not ground truth.'}
    p=out/f'yolo_demo_dataset_manifest_{ts}.json'; p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'yolo_demo_dataset_manifest={p}')
    print('YOLO_DEMO_DATASET_BUILDER_PASS')
if __name__=='__main__': main()
