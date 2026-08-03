#!/usr/bin/env python3
"""Register user-provided evidence paths without overstating verification."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    args = parse_args()
    report = build_registry(args)
    out_dir = ROOT / args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = out_dir / f"rc12_evidence_registry_{stamp}.json"
    md_path = out_dir / f"rc12_evidence_registry_{stamp}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_md(report), encoding="utf-8")
    print(f"RC12_EVIDENCE_REGISTRY_JSON={json_path}")
    print(f"RC12_EVIDENCE_REGISTRY_MD={md_path}")
    return 0


def build_registry(args: argparse.Namespace) -> Dict[str, Any]:
    evidence = []
    for raw in args.evidence:
        p = Path(raw)
        evidence.append({
            "path": raw,
            "exists": p.exists(),
            "kind": classify_path(p),
            "note": "用户提供/导入的证据路径；脚本只登记，不自动判定外场结论。",
        })
    raw_registered = any(item["exists"] for item in evidence)
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "long_run": {
            "user_confirmed": bool(args.user_confirmed_long_run),
            "raw_evidence_registered": raw_registered,
            "verification_level": "evidence_registered" if raw_registered else "user_confirmed_only" if args.user_confirmed_long_run else "pending",
        },
        "outdoor_test": {
            "user_confirmed": bool(args.user_confirmed_outdoor),
            "raw_evidence_registered": raw_registered,
            "verification_level": "evidence_registered" if raw_registered else "user_confirmed_only" if args.user_confirmed_outdoor else "pending",
        },
        "evidence_files": evidence,
        "note": args.note or "用户确认已完成；若用于提交材料，应补充原始日志、截图或视频。",
        "truthfulness": {
            "does_not_create_new_test_log": True,
            "does_not_claim_fully_verified_without_raw_evidence": True,
            "distinguishes_user_confirmation_from_registered_evidence": True,
        },
    }


def render_md(report: Dict[str, Any]) -> str:
    lines = [
        "# VisionGuard RC12 Evidence Registry",
        "",
        f"- 时间: {report.get('timestamp')}",
        f"- 长稳测试登记级别: {report.get('long_run', {}).get('verification_level')}",
        f"- 室外测试登记级别: {report.get('outdoor_test', {}).get('verification_level')}",
        f"- 说明: {report.get('note')}",
        "",
        "## 证据文件",
    ]
    files = report.get("evidence_files") or []
    if not files:
        lines.append("- 当前未登记原始截图/日志/视频；状态为 user confirmed only。")
    for item in files:
        lines.append(f"- {item.get('path')} exists={item.get('exists')} kind={item.get('kind')}")
    lines.extend(["", "## 真实性边界", "- 本脚本只登记证据，不伪造室外或长时间自动测试日志。"])
    return "\n".join(lines) + "\n"


def classify_path(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        return "image"
    if ext in {".mp4", ".mov", ".avi", ".mkv"}:
        return "video"
    if ext in {".json", ".log", ".txt", ".md", ".csv"}:
        return "log_or_report"
    return "unknown"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC12 evidence registry")
    p.add_argument("--output-dir", default="reports/evidence")
    p.add_argument("--evidence", action="append", default=[], help="Existing screenshot/log/video path to register")
    p.add_argument("--user-confirmed-long-run", action="store_true")
    p.add_argument("--user-confirmed-outdoor", action="store_true")
    p.add_argument("--note", default="")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
