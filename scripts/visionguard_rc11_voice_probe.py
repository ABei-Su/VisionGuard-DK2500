#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.voice.rc11_voice_probe import DEFAULT_VOICE_BY_ID, probe_voice_readonly, write_voice_report
def main() -> int:
    p=argparse.ArgumentParser(description="RC11 voice USB read-only probe")
    p.add_argument("--port", default=DEFAULT_VOICE_BY_ID); p.add_argument("--seconds", type=float, default=5.0); p.add_argument("--read-only", action="store_true")
    a=p.parse_args()
    if not a.read_only:
        print("RC11_VOICE_PROBE_REFUSED reason=read_only_required commands_sent=False"); return 2
    out=ROOT/"reports"/"rc11"; log=ROOT/"logs"/"rc11"; out.mkdir(parents=True, exist_ok=True); log.mkdir(parents=True, exist_ok=True)
    raw=log/f"voice_probe_raw_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    result=probe_voice_readonly(a.port, seconds=a.seconds, raw_log=raw)
    write_voice_report(result, out/"voice_module_status.json", out/"voice_module_status.md")
    print(f"RC11_VOICE_READONLY_DONE candidate_present={result.candidate_present} readable_baud={result.readable_baud} protocol_confirmed={result.protocol_confirmed} read_only={result.read_only} commands_sent={result.commands_sent} raw_log={raw}")
    return 0
if __name__=="__main__": raise SystemExit(main())
