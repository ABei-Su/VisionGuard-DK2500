#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.dataset.rc9_pseudo_label import build_review_csv, load_detections, make_pseudo_label_contact_sheet


def main() -> int:
    args = parse_args()
    session = Path(args.session)
    class_filter = [c.strip() for c in args.class_filter.split(",") if c.strip()] if args.class_filter else None
    out = build_review_csv(session, min_conf=args.min_conf, class_filter=class_filter, auto_accept_min_conf=args.auto_accept_min_conf)
    sheet = make_pseudo_label_contact_sheet(session)
    rows = load_detections(session)
    print(
        "RC9_PSEUDO_LABEL_REVIEW_PASS "
        f"session={session} detections={len(rows)} labels_review_csv={out} "
        f"contact_sheet={sheet or 'none'} labels_are_pseudo=True manual_ground_truth=False"
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build RC9 pseudo-label review CSV")
    parser.add_argument("--session", required=True)
    parser.add_argument("--min-conf", type=float, default=0.0)
    parser.add_argument("--class-filter", default="")
    parser.add_argument("--auto-accept-min-conf", type=float, default=None)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
