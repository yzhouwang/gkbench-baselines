"""Locate the first different public decision in each held-out complete trajectory."""
from pathlib import Path
import csv,json,math,statistics
from collections import defaultdict
HERE=Path(__file__).resolve().parent
def main():
    with (HERE/'match/paired.csv').open() as f:rows=list(csv.DictReader(f))
    groups=defaultdict(list);allrows=[]
    for r in rows:
        arms=[json.loads((HERE/'match/receipts/wall'/arm/r['id']/f"{r['slot']}.json").read_bytes()) for arm in ('fan','challenger')]
        scores=[a['score'] for a in arms];base,challenge=(a['moves'] for a in arms)
        first=next(((i,b,c) for i,(b,c) in enumerate(zip(base,challenge)) if b['action']!=c['action']),None)
        if first is None:
            assert len(base)==len(challenge) and scores[0]==scores[1]
            continue
        step,b,c=first
        src,dst=b['action'][0],c['action'][0]
        x=dict(id=r['id'],slot=int(r['slot']),specialty=r['specialty'],round=r['round'],step=step,
               source=src,dest=dst,accepted_new=bool(c['metrics'].get('proposer_changed')),base=scores[0],challenger=scores[1],log_gain=math.log(scores[1]/scores[0]))
        allrows.append(x);groups[(src,dst)].append(x)
    summary=[]
    for (source,dest),v in sorted(groups.items()):
        summary.append(dict(source=source,dest=dest,games=len(v),win=sum(r['log_gain']>0 for r in v),loss=sum(r['log_gain']<0 for r in v),geo_pct=100*math.expm1(statistics.mean(r['log_gain'] for r in v)),score_difference=sum(r['challenger']-r['base'] for r in v)))
    (HERE/'first-divergences.json').write_text(json.dumps(dict(groups=summary,first=allrows),indent=2)+'\n')
    print(summary)
    print('same trajectories',len(rows)-len(allrows),'proposed',sum(x['accepted_new'] for x in allrows))
if __name__=='__main__':main()
