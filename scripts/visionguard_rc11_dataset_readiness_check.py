#!/usr/bin/env python3
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.readiness.rc11_dataset_readiness import check, write

def main() -> int:
    out=ROOT/"reports"/"rc11"
    out.mkdir(parents=True, exist_ok=True)
    data=check(ROOT)
    write(data, out)
    print("RC11_DATASET_READINESS_DONE " + " ".join(f"{k}={v}" for k,v in data.items() if not isinstance(v,(list,dict))))
    return 0
if __name__=="__main__": raise SystemExit(main())
