#!/usr/bin/env python3
"""Check documentation for overclaims before H30/G60 hardware arrives."""
from __future__ import annotations
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PATTERNS=[('custom_model_trained',re.compile(r'custom\s+(visionguard\s+)?model.*\b(trained|complete|completed)\b',re.I),'Use: Custom model NOT TRAINED.'),('h30_real_verified',re.compile(r'h30.*(real verified|实机.*完成)',re.I),'Use: H30 pending real validation.'),('g60_real_verified',re.compile(r'g60.*(real verified|实机.*完成)',re.I),'Use: G60 pending real validation.'),('voice_done',re.compile(r'voice recognition completed|语音识别.*完成',re.I),'Use: voice protocol unknown/probe-only.'),('metrics_claim',re.compile(r'\bmAP\b.*verified|precision.*recall.*verified',re.I),'Use: no ground-truth metrics yet.'),('safety_overclaim',re.compile(r'100%\s+safe|fully autonomous certified safety',re.I),'Avoid absolute safety claims.')]
NEGATIVE_CONTEXT=re.compile(r'\b(no|not|without|pending|cannot|do not|don\'t|未|没有|不要|不可)\b|not yet|not trained|not completed|does not claim|ground[- ]truth.*require',re.I)

def main():
    p=argparse.ArgumentParser(description='Check docs for unsafe RC4.5 claims.'); p.add_argument('--output-json',default='reports/rc45_docs_claims.json'); p.add_argument('--output-md',default='reports/rc45_docs_claims.md'); args=p.parse_args()
    findings=[]
    for doc in sorted((ROOT/'docs').glob('*.md')):
        txt=doc.read_text(encoding='utf-8',errors='replace')
        lines=txt.splitlines()
        for name,pat,suggest in PATTERNS:
            for line_no,line in enumerate(lines,1):
                if not pat.search(line):
                    continue
                context=' '.join(lines[max(0,line_no-6):min(len(lines),line_no+2)])
                if NEGATIVE_CONTEXT.search(context) or re.search(r'only when|requires?|条件|前提', context, re.I):
                    continue
                findings.append({'file':str(doc.relative_to(ROOT)),'line':line_no,'claim':name,'suggestion':suggest,'level':'WARNING'})
    overall='PASS_WITH_WARNINGS' if findings else 'PASS'
    payload={'overall':overall,'findings':findings}; _write(payload,args.output_json,args.output_md); print('RC45_DOC_CLAIMS='+overall); return 0

def _write(payload,json_out,md_out):
    jp,mp=ROOT/json_out,ROOT/md_out; jp.parent.mkdir(parents=True,exist_ok=True); jp.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); lines=['# RC4.5 Documentation Claim Check','',f"Overall: **{payload['overall']}**",'']; lines += [f"- WARNING `{f['file']}` {f['claim']}: {f['suggestion']}" for f in payload['findings']] or ['No overclaim patterns found.']; mp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
if __name__=='__main__': raise SystemExit(main())
