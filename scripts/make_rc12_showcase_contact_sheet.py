#!/usr/bin/env python3
"""Build a clean RC12 product showcase contact sheet."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["overview", "perception", "safety", "operations", "topology", "data_pipeline", "readiness", "ml_workflow", "voice_workbench", "truthfulness", "demo", "health"]


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC12_CONTACT_SHEET_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    inp = resolve(args.input_dir)
    out = resolve(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tiles = []
    missing = []
    for page in PAGES:
        path = inp / f"{page}.png"
        img = cv2.imread(str(path)) if path.exists() else None
        if img is None:
            missing.append(page)
            img = np.zeros((args.tile_height, args.tile_width, 3), dtype=np.uint8)
            img[:] = (13, 22, 34)
            cv2.putText(img, f"MISSING {page.upper()}", (24, args.tile_height // 2), cv2.FONT_HERSHEY_DUPLEX, 0.62, (239, 65, 82), 2, cv2.LINE_AA)
        else:
            img = cv2.resize(img, (args.tile_width, args.tile_height), interpolation=cv2.INTER_AREA)
        cv2.rectangle(img, (0, args.tile_height - 28), (args.tile_width, args.tile_height), (5, 10, 18), -1)
        cv2.putText(img, page.upper(), (14, args.tile_height - 9), cv2.FONT_HERSHEY_DUPLEX, 0.46, (236, 244, 252), 1, cv2.LINE_AA)
        tiles.append(img)
    sheet = np.vstack([np.hstack(tiles[:6]), np.hstack(tiles[6:12])])
    if not cv2.imwrite(str(out), sheet):
        print(f"RC12_CONTACT_SHEET_FAIL reason=imwrite_failed path={out}")
        return 1
    print(f"RC12_CONTACT_SHEET_SAVED path={out} pages={len(PAGES)-len(missing)} missing={','.join(missing) or 'none'}")
    return 0 if not missing else 2


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Make RC12 showcase contact sheet")
    p.add_argument("--input-dir", default="reports/rc12/product_pages")
    p.add_argument("--out", default="reports/rc12/rc12_product_contact_sheet.png")
    p.add_argument("--tile-width", type=int, default=640)
    p.add_argument("--tile-height", type=int, default=360)
    return p.parse_args()


def resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())
