#!/usr/bin/env python3
"""Chinese UI audit for RC12 helmet-mounted Product Console and Web.

Display/reporting layer only. This script does not modify sensors, runtime,
alerts, Nano/Arduino, voice commands, models, or training artifacts.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.ui.rc12_font import font_status  # noqa: E402

OUT_DIR = ROOT / "reports" / "helmet_mount" / "cn_ui_polish"
TERMS = [
    "指挥总览",
    "三路摄像头",
    "H30 惯导姿态",
    "G60 GNSS",
    "LiDAR 激光雷达",
    "YOLO / OpenVINO 推理",
    "硬件拓扑",
    "就绪度检查",
    "语音与系统健康",
    "真实性边界",
]
WEB_TERMS = [
    "指挥总览",
    "头盔硬件",
    "感知层",
    "安全融合",
    "数据流程",
    "就绪度",
    "模型工作流",
    "语音工作台",
    "真实性边界",
    "未验证",
]


def contains_terms(path: Path, terms: list[str]) -> dict[str, bool]:
    text = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
    return {term: term in text for term in terms}


def run_demo_shot(page: str, out_dir: Path) -> tuple[bool, str]:
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "visionguard_rc12_product_console.py"),
        "--mode",
        "demo",
        "--headless",
        "--lang",
        "zh",
        "--page",
        page,
        "--seconds",
        "0.35",
        "--save-screenshots-dir",
        str(out_dir.relative_to(ROOT)),
        "--screenshot-every-sec",
        "0.2",
    ]
    try:
        proc = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        return proc.returncode == 0, proc.stdout[-1200:]
    except Exception as exc:
        return False, repr(exc)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    page_source = ROOT / "src" / "visionguard" / "ui" / "rc12_product_pages.py"
    web_index = ROOT / "web_static" / "rc12" / "index.html"
    web_app = ROOT / "web_static" / "rc12" / "app.js"
    font = font_status()
    product_terms = contains_terms(page_source, TERMS)
    web_terms = contains_terms(web_index, WEB_TERMS)
    app_terms = contains_terms(web_app, ["LANG", "localStorage", "zh", "en"])
    shot_results = {}
    for page in ["overview", "cameras", "h30_imu", "g60_gnss", "lidar", "yolo_openvino", "topology", "readiness", "voice_health", "truthfulness"]:
        ok, output = run_demo_shot(page, OUT_DIR)
        shot_results[page] = {"ok": ok, "tail": output}
    screenshots = sorted(str(p.relative_to(ROOT)) for p in OUT_DIR.glob("rc12_demo_*.png"))
    missing_product = [k for k, v in product_terms.items() if not v]
    missing_web = [k for k, v in web_terms.items() if not v]
    failed_shots = [k for k, v in shot_results.items() if not v["ok"]]
    result = "PASS"
    if missing_product or missing_web or failed_shots or not font.get("font_found"):
        result = "WARN"
    report = {
        "timestamp": stamp,
        "result": result,
        "font": font,
        "product_terms": product_terms,
        "web_terms": web_terms,
        "web_i18n_switch_present": app_terms,
        "screenshot_count": len(screenshots),
        "screenshots": screenshots,
        "failed_screenshot_pages": failed_shots,
        "notes": [
            "Audit checks display/source terms and short demo screenshots only.",
            "It does not touch sensor runtime, parser, alerts, voice commands, Nano/Arduino, models, or training.",
        ],
    }
    json_path = OUT_DIR / f"cn_ui_audit_{stamp}.json"
    md_path = OUT_DIR / f"cn_ui_audit_{stamp}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        "# RC12 中文 UI 自查报告",
        "",
        f"- result: {result}",
        f"- font_found: {font.get('font_found')}",
        f"- font_path: {font.get('font_path')}",
        f"- screenshot_count: {len(screenshots)}",
        f"- missing_product_terms: {missing_product or 'none'}",
        f"- missing_web_terms: {missing_web or 'none'}",
        f"- failed_screenshot_pages: {failed_shots or 'none'}",
        "",
        "## 截图",
    ]
    md.extend([f"- `{x}`" for x in screenshots[:24]])
    md.extend([
        "",
        "## 边界",
        "- 只检查中文 UI / Web 展示文本和短时 demo 截图。",
        "- 未修改底层传感器、runtime、Nano/Arduino、alerts、voice commands、模型或训练。",
    ])
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"RC12_CN_UI_AUDIT_{result} json={json_path} md={md_path}")
    return 0 if result in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
