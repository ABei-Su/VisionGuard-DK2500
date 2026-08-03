#!/usr/bin/env python3
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.readiness.rc11_dataset_readiness import check as check_dataset
from visionguard.readiness.rc11_annotation_readiness import check as check_annotation
from visionguard.readiness.rc11_training_readiness import check, write
def main() -> int:
    out=ROOT/"reports"/"rc11"; out.mkdir(parents=True, exist_ok=True)
    dataset=check_dataset(ROOT); annotation=check_annotation(dataset); data=check(annotation,dataset); write(data,out)
    print(f"RC11_TRAINING_READINESS_DONE TRAINING_READY={data.get('TRAINING_READY')} custom_model_trained={data.get('custom_model_trained')} reason={data.get('reason')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
