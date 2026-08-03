#!/usr/bin/env python3
from __future__ import annotations
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.readiness.rc11_dataset_readiness import check as check_dataset
from visionguard.readiness.rc11_annotation_readiness import check, write
def main() -> int:
    out=ROOT/"reports"/"rc11"; out.mkdir(parents=True, exist_ok=True)
    data=check(check_dataset(ROOT)); write(data,out)
    print(f"RC11_ANNOTATION_READINESS_DONE annotation_ready={data.get('annotation_ready')} manual_ground_truth={data.get('manual_ground_truth')} accepted_labels_count={data.get('accepted_labels_count')} reason={data.get('reason')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
