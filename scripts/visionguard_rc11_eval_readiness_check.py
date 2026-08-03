#!/usr/bin/env python3
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.readiness.rc11_dataset_readiness import check as check_dataset
from visionguard.readiness.rc11_annotation_readiness import check as check_annotation
from visionguard.readiness.rc11_eval_readiness import check, write
def main() -> int:
    out=ROOT/"reports"/"rc11"; out.mkdir(parents=True, exist_ok=True)
    annotation=check_annotation(check_dataset(ROOT)); data=check(annotation); write(data,out)
    print(f"RC11_EVAL_READINESS_DONE MAP_AVAILABLE={data.get('MAP_AVAILABLE')} precision_recall_available={data.get('precision_recall_available')} reason={data.get('reason')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
