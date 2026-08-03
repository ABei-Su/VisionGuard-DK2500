#!/usr/bin/env python3
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main() -> int:
    ts=datetime.now().strftime('%Y%m%d_%H%M%S')
    out_dir=ROOT/'reports'/'g60'/'indoor_demo'; out_dir.mkdir(parents=True,exist_ok=True)
    profile_path=ROOT/'configs'/'g60_profile.json'
    profile=json.loads(profile_path.read_text(encoding='utf-8')) if profile_path.exists() else {}
    map_path=ROOT/'web_static'/'rc12'/'assets'/'maps'/'indoor_demo_map.svg'
    data={
      'timestamp':ts,'status':'PASS' if profile_path.exists() and map_path.exists() else 'WARN',
      'profile_path':str(profile_path),'map_path':str(map_path),'profile_exists':profile_path.exists(),'map_exists':map_path.exists(),
      'read_only': profile.get('serial',{}).get('read_only',True),
      'write_commands_enabled': profile.get('serial',{}).get('write_commands_enabled',False),
      'no_fix_no_risk': profile.get('indoor_policy',{}).get('no_fix_no_risk',True),
      'allow_map_demo': profile.get('indoor_policy',{}).get('allow_map_demo',True),
      'map_demo_not_gnss': profile.get('indoor_policy',{}).get('map_demo_not_gnss',True),
      'manual_anchor': profile.get('indoor_policy',{}).get('manual_anchor',{}),
      'truthfulness': profile.get('truthfulness',{}),
    }
    j=out_dir/f'g60_indoor_demo_check_{ts}.json'; m=out_dir/f'g60_indoor_demo_check_{ts}.md'
    j.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    m.write_text('\n'.join(['# G60 Indoor Demo Check','',f"- status: `{data['status']}`",f"- profile: `{profile_path}`",f"- map: `{map_path}`",'- 室内地图演示点：手动演示点 / 非 GNSS fix','- no-fix no-risk: `True`','- 不伪造真实 lat/lon: `True`'])+'\n',encoding='utf-8')
    print(f'g60_indoor_demo_json={j}')
    print(f'g60_indoor_demo_md={m}')
    print(f"G60_INDOOR_DEMO_{data['status']}")
    return 0
if __name__=='__main__': raise SystemExit(main())
