"""Check public plan lookup on every held-out question without consulting a hidden suffix."""
from pathlib import Path
import json
import os
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def read(p):return json.loads(p.read_bytes())

def main():
    os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib')
    from gkbench.referee import Referee
    qs=read(HERE/'panel.json')['questions']
    model=read(HERE.parent/'model/draw-model.json')
    expected={'PLAN1':'2','PLAN2':'3','PLAN3':'4'}
    rows=[]
    for q in qs:
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"),q['seeds'][0])
        obs=ref.obs()['exam']
        key=str(obs.get('plan') or model['public_idol_plans'].get(obs.get('idol'),0))
        rows.append(dict(id=q['id'],expected=expected[q['plan']],public_exam_plan=obs.get('plan'),idol=obs.get('idol'),resolved_plan=key,specific=key in model['tables'],correct=key==expected[q['plan']]))
    doc={'rows':rows,'correct':sum(r['correct'] for r in rows),'specific':sum(r['specific'] for r in rows),'public_idol_lookups':sum(not r['public_exam_plan'] for r in rows)}
    (HERE/'plan-audit.json').write_text(json.dumps(doc,indent=2)+'\n')
    print({k:v for k,v in doc.items() if k!='rows'})

if __name__=='__main__':main()
