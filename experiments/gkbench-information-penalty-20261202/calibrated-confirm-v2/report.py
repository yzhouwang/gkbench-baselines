"""Replay each release/priced trace under the original native rules and report paired differences."""
from collections import Counter
import csv,hashlib,json,os,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'bench'))
import report as baseline_report
stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(stock)
from gkbench import engine
from gkbench.referee import Referee

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    engine.setup();assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    panel=read(HERE/'panel.json')['questions'];cells=[];raw=[];verified=[];fails=[];mismatches=[]
    manifests={a:sha(HERE/f'{a}-freeze.json') for a in ['fan','priced']}
    for q in panel:
        cfg=ROOT/'gkbench-p3-full-20261201/questions'/(q['id']+'.json');assert sha(cfg)==q['sha256']
        for slot,seed in enumerate(q['seeds']):
            row=dict(question=q['id'],family=q['family'],collection=q['collection'],plan=q['plan'],slot=slot,seed=seed);arms={}
            for arm in manifests:
                path=HERE/'receipts/wall'/arm/q['id']/f'{slot}.json';err=HERE/'errors'/arm/q['id']/f'{slot}.json'
                if not path.exists():
                    e=read(err);assert (e['id'],e['slot'],e['arm'],e['manifest_sha'])==(q['id'],slot,arm,manifests[arm]);fails.append(dict(arm=arm,question=q['id'],slot=slot,error=e['traceback'].splitlines()[-1]));continue
                d=read(path);assert (d['id'],d['seed'],d['deal'],d['arm'],d['manifest_sha'],d['scope_sha256'])==(q['id'],seed,slot,arm,manifests[arm],sha(HERE/'panel.json'))
                ref=Referee(read(cfg),seed)
                for m in d['moves']:
                    a=tuple(m['action']);assert a in ref.legal();ref.step(a)
                assert ref.finished and d['finished'] and d['replay_verified'] and ref.score==d['score']
                verified.append(dict(arm=arm,id=q['id'],seed=seed,slot=slot,moves=len(d['moves']),score=ref.score,receipt_sha=sha(path)))
                arms[arm]=d;row[arm+'_score']=ref.score;row[arm+'_cpu']=sum(m['metrics'].get('policy_cpu_seconds',0) for m in d['moves'])
            if len(arms)==2:
                cells.append((q,slot,arms['priced'],arms['fan']))
                row['first_diff']=baseline_report.first_diff(arms['priced'],arms['fan'])
            raw.append(row)
    assert len(verified)+len(fails)==2*sum(len(q["seeds"]) for q in panel)
    positive=baseline_report.summarize_scores(cells);cpu={a:baseline_report.policy_times([cell[j] for cell in cells]) for j,a in [(2,'priced'),(3,'fan')]}
    cpu_metric='scorer_lifetime_cpu_s' if cpu['fan']['hard'] or cpu['priced']['hard'] else 'decision_cpu_s'
    total=Counter()
    for _,_,priced,fan in cells:
        for m in priced['moves']:
            total.update(m['metrics'].get('info_price',{}))
    res=dict(contrasts=positive,cpu=cpu,cost_source=cpu_metric,elapsed_cpu_pct=100*(cpu['priced'][cpu_metric]/cpu['fan'][cpu_metric]-1),divergent_games=sum(r.get('first_diff') is not None for r in raw),verified_games=len(verified),verified_moves=sum(x['moves'] for x in verified),failures=fails,mechanism=total)
    (HERE/'summary.json').write_text(json.dumps(res,indent=2)+'\n')
    (HERE/'stock-replay.json').write_text(json.dumps(dict(rules=67,kernel=sha(stock),verified=verified,errors=fails),indent=2)+'\n')
    with (HERE/'scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in raw for k in r)));w.writeheader();w.writerows(raw)
    print(json.dumps(res,indent=2))
if __name__=='__main__':main()
