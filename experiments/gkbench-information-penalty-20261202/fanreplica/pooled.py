"""Descriptive union of two separately reported, disjoint direct FanBudget panels."""
import csv,json,math
from pathlib import Path
import sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/'bench'))
import report as methods

def read(p):return json.loads(p.read_bytes())
def main():
    rows=[];seen=set();seeds=set(); cpu={"fan":0.,"priced":0.}
    for label in ('fanbench','fanreplica'):
        suite=H.parent/label;p=read(suite/'panel.json')['questions'];fams={q['family'] for q in p}
        sd={seed for q in p for seed in q['seeds']};assert not fams & seen and not sd & seeds;seen.update(fams);seeds.update(sd)
        summary=read(suite/'summary.json');lookup={q['id']:q for q in p}
        for arm in cpu: cpu[arm] += summary['cpu'][arm]['decision_cpu_s']
        for r in csv.DictReader((suite/'scores.csv').open()):
            q=lookup[r['question']]
            if r.get('fan_score') and r.get('priced_score'):
                rows.append((q,int(r['slot']),dict(score=int(r['priced_score'])),dict(score=int(r['fan_score']))))
    out=methods.summarize_scores(rows)
    out["decision_cpu_s"]=cpu
    out["decision_cpu_pct"]=100*(cpu["priced"]/cpu["fan"]-1)
    # Leave-one-family-out range only describes robustness, not a new generalization bound.
    avg=lambda a: 100*math.expm1(sum(a)/len(a))
    by={}
    for q,i,a,b in rows:by.setdefault(q['family'],[]).append(math.log(a['score']/b['score']))
    ef={f:sum(v)/len(v) for f,v in by.items()};out['family_wtl']=[sum(x>0 for x in ef.values()),sum(x==0 for x in ef.values()),sum(x<0 for x in ef.values())]
    drop=[avg([v for g,v in ef.items() if g!=f]) for f in ef]
    out['leave_one_family_out_range_pct']=[min(drop),max(drop)]
    out['scope']='Descriptive aggregate. Phase two was initiated after observing phase one; primary phase-specific estimates retain precedence.'
    (H/'descriptive-union.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
