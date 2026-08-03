#!/usr/bin/env python3
"""Build a clean RC7 contact sheet and copy per-page demo screenshots."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

try:
    import cv2
    import numpy as np
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"OpenCV/numpy are required in the project venv: {exc}")

PAGES = ["overview", "cameras", "lidar", "h30", "g60", "fusion", "recording", "health"]


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input_dir)
    out = Path(args.out)
    demo_dir = Path(args.demo_pages_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    demo_dir.mkdir(parents=True, exist_ok=True)

    tiles = []
    copied = []
    for page in PAGES:
        src = select_page_image(input_dir, page, args.prefer_index)
        if src is None:
            print(f"RC7_CONTACT_SHEET_MISSING page={page}")
            continue
        demo_path = demo_dir / f"{page}.png"
        shutil.copyfile(src, demo_path)
        copied.append(demo_path)
        img = cv2.imread(str(src))
        if img is None:
            print(f"RC7_CONTACT_SHEET_READ_FAILED path={src}")
            continue
        tile = cv2.resize(img, (args.tile_width, args.tile_height))
        if args.label:
            draw_small_label(tile, page)
        tiles.append(tile)
        print(f"RC7_DEMO_PAGE_SAVED page={page} path={demo_path}")

    if len(tiles) != 8:
        print(f"RC7_CONTACT_SHEET_FAILED tiles={len(tiles)} expected=8")
        return 1

    sheet = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
    ok = cv2.imwrite(str(out), sheet)
    if not ok:
        print(f"RC7_CONTACT_SHEET_FAILED path={out} reason=imwrite_failed")
        return 1
    print(f"RC7_CONTACT_SHEET_SAVED path={out}")
    print(f"RC7_CONTACT_SHEET_SUMMARY tiles=8 demo_pages={len(copied)} label={args.label}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build clean RC7 contact sheet from page screenshots")
    parser.add_argument("--input-dir", default="reports/rc7_ui/screenshots_rc7_3")
    parser.add_argument("--out", default="reports/rc7_ui/rc7_3_clean_contact_sheet.png")
    parser.add_argument("--demo-pages-dir", default="reports/rc7_ui/demo_pages")
    parser.add_argument("--tile-width", type=int, default=640)
    parser.add_argument("--tile-height", type=int, default=360)
    parser.add_argument("--prefer-index", type=int, default=1, help="0-based screenshot index to use per page when available")
    parser.add_argument("--label", action="store_true", help="Add a small non-obtrusive bottom label to each tile")
    return parser.parse_args()


def select_page_image(input_dir: Path, page: str, prefer_index: int) -> Path | None:
    files = sorted(input_dir.glob(f"*{page}*.png"))
    if not files:
        return None
    idx = min(max(0, prefer_index), len(files) - 1)
    return files[idx]


def draw_small_label(img: np.ndarray, page: str) -> None:
    h, _w = img.shape[:2]
    label = page.upper()
    cv2.rectangle(img, (8, h - 30), (150, h - 8), (10, 14, 20), -1)
    cv2.rectangle(img, (8, h - 30), (150, h - 8), (80, 90, 105), 1)
    cv2.putText(img, label, (16, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (230, 236, 242), 1, cv2.LINE_AA)


if __name__ == "__main__":
    raise SystemExit(main())
