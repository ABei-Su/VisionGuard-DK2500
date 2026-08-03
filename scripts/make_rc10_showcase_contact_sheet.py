#!/usr/bin/env python3
"""Build a clean RC10.1 product showcase contact sheet.

This script only reads exported PNG screenshots and writes a summary image.
It does not touch runtime, fusion, sensors, alerts, voice, or model files.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore


PAGES = ["overview", "cameras", "safety", "lidar", "pose", "gnss", "yolo", "health", "recording", "demo"]


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC10_1_CONTACT_SHEET_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    input_dir = resolve_path(args.input_dir)
    out = resolve_path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    tiles = []
    missing = []
    for page in PAGES:
        path = find_page_image(input_dir, page)
        if path is None:
            missing.append(page)
            tiles.append(make_missing_tile(page, args.tile_width, args.tile_height))
            continue
        img = cv2.imread(str(path))
        if img is None:
            missing.append(page)
            tiles.append(make_missing_tile(page, args.tile_width, args.tile_height))
            continue
        tiles.append(make_tile(img, page, args.tile_width, args.tile_height))

    while len(tiles) < 10:
        tiles.append(np.zeros((args.tile_height, args.tile_width, 3), dtype=np.uint8))

    rows = [
        np.hstack(tiles[:5]),
        np.hstack(tiles[5:10]),
    ]
    sheet = np.vstack(rows)
    ok = cv2.imwrite(str(out), sheet)
    if not ok:
        print(f"RC10_1_CONTACT_SHEET_FAIL reason=imwrite_failed path={out}")
        return 1
    print(f"RC10_1_CONTACT_SHEET_SAVED path={out} pages={len(PAGES) - len(missing)} missing={','.join(missing) or 'none'}")
    return 0 if not missing else 2


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Make RC10.1 clean contact sheet")
    p.add_argument("--input-dir", default="reports/rc10_1/product_pages")
    p.add_argument("--out", default="reports/rc10_1/rc10_1_product_contact_sheet.png")
    p.add_argument("--tile-width", type=int, default=480)
    p.add_argument("--tile-height", type=int, default=270)
    return p.parse_args()


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def find_page_image(root: Path, page: str) -> Path | None:
    direct = root / f"{page}.png"
    if direct.exists():
        return direct
    matches = sorted(root.glob(f"*{page}*.png"))
    return matches[0] if matches else None


def make_tile(img: "np.ndarray", page: str, width: int, height: int) -> "np.ndarray":
    resized = cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)
    overlay_h = 28
    cv2.rectangle(resized, (0, height - overlay_h), (width, height), (8, 14, 22), -1)
    cv2.putText(
        resized,
        page.upper(),
        (14, height - 9),
        cv2.FONT_HERSHEY_DUPLEX,
        0.48,
        (232, 240, 248),
        1,
        cv2.LINE_AA,
    )
    return resized


def make_missing_tile(page: str, width: int, height: int) -> "np.ndarray":
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:] = (18, 27, 39)
    cv2.rectangle(img, (0, 0), (width - 1, height - 1), (235, 64, 82), 2)
    cv2.putText(img, f"MISSING {page.upper()}", (24, height // 2), cv2.FONT_HERSHEY_DUPLEX, 0.65, (235, 64, 82), 2, cv2.LINE_AA)
    return img


if __name__ == "__main__":
    raise SystemExit(main())
