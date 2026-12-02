from pathlib import Path
import json,math,statistics
from gkbench import engine
from gkbench.referee import Referee
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;WORK=STUDY.parent
def main():
    rows=[]
    engine.setup();assert Path(engine.native()[0].lib._name).name=='libgkmscore.dylib'
    for f in sorted((STUDY/'development/receipts/wall/card_only').glob('*/0.json')):
        d=json.loads(f.read_bytes())
        b=json.loads((WORK/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/f.parent.name/f.name).read_bytes())
        q=json.loads((WORK/'gkbench-p3-full-20261201/questions'/f"{d['id']}.json").read_bytes())
        assert d['seed']==b['seed']
        for case in (b,d):
            r=Referee(q,d['seed'])
            for m in case['moves']:
                a=tuple(m['action']);assert a in r.legal();r.step(a)
            assert r.finished and r.score==case['score']
        rows.append(dict(id=d['id'],fan=b['score'],card_only=d['score'],vetoes=sum(m['metrics'].get('card_only_veto',0) for m in d['moves']),hard=sum(bool(m['metrics'].get('hard_timeout')) for m in d['moves'])))
    assert len(rows)==8
    gains=[math.log(r['card_only']/r['fan']) for r in rows]
    res=dict(games=len(gains),geo_pct=100*math.expm1(statistics.mean(gains)),wins=sum(x>0 for x in gains),ties=gains.count(0),losses=sum(x<0 for x in gains),vetoes=sum(r['vetoes'] for r in rows),hard=sum(r['hard'] for r in rows),pairs=rows)
    print({k:v for k,v in res.items() if k!='pairs'})
    (HERE/'development-results.json').write_text(json.dumps(res,indent=2)+'\n')
if __name__=='__main__':main()
