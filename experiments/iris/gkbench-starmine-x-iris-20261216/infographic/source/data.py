"""Create the poster data from the archived GKBench report and matched scores."""
from pathlib import Path
import sys
import math, csv, json, statistics
src=Path(__file__).resolve().parent
hif=src.parents[1]/"official"
other=src.parents[2]/'gkbench-starmine-x-iris-sets-20261216'
original=src.parents[2]/'gkbench-starmine-x-prism-20261211'/'official'
read=lambda file:json.loads(file.read_bytes())
def read_board(f):
    b=read(f)
    return b.get('row',b)
def rows(f):
    with f.open(encoding="utf-8-sig") as fp: return list(csv.DictReader(fp))
def geo(ds):
    return 100*math.expm1(statistics.fmean(math.log(i/p) for i,p in ds if min(i,p)>0))
paired=rows(other/'paired.csv')
hrows=rows(hif/'paired.csv')
display=read(hif/'display.json')
out=dict(as_of=display['observed_date_HKT'], leaderboard=display['url'],sets=[])
allpairs=[]
for key,total in [('hif',960),('nia',156),('hajime',96),('idolroad',161)]:
    is_hif=key=="hif"
    a=read_board((hif if is_hif else other/'official')/(key+".board.json"))
    p=read_board(original/'hif.board.json' if is_hif else other/'official'/(key+".prism.board.json"))
    assert a['params']['gate']=='lin_greedy' and a['step_seconds']==10 and a['engine']['rules_version']==67
    rr=hrows if is_hif else [row for row in paired if row['collection']==key]
    if key=="idolroad":
        assert [r["question"] for r in rr if not r["iris"] or not r["prism"]]==["AS-DKZPWSS9"]
        rr=[r for r in rr if r["iris"] and r["prism"]]
    assert len({(r["question"],r["slot"]) for r in rr})==len(rr)==a['n']==p['n']
    ds=[(int(r['Iris']),int(r['Starmine-X Prism'])) if is_hif else (int(r['iris']),int(r['prism'])) for r in rr]
    allpairs.extend(ds)
    npos=sum(min(i,j)>0 for i,j in ds)
    for j,rec in enumerate([a,p]):
        assert math.isclose(statistics.fmean(d[j] for d in ds),rec['mean'],abs_tol=1e-6)
        assert npos<=rec['vs_oracle']['n'] and rec['errors']==0
    if is_hif:
        assert display['rows'][0]['run']==a['run'] and display['rows'][0]['rank']==1
        out.update(hif_rank=1, hif_se=a['vs_oracle']['se']*100,hif_steps=sum(int(r['decisions']) for r in rr),
            hif_timeout_steps=a['over'],hif_errors=a['errors'],hif_avg_seconds=a['ep_think_s'],hif_mean=round(a['mean']),
            hif_by_type={group:geo([d for r,d in zip(rr,ds) if r['plan']==group]) for group in ['Sense','Logic','Anomaly']})
    out["sets"].append(dict(key=key,accepted=len(ds),planned=total,positive=npos,change=geo(ds),iris=100*a['vs_oracle']['geo'],prism=100*p['vs_oracle']['geo'],
        iris_url="https://gakumas.wiki/runs/"+a['run'],prism_url="https://gakumas.wiki/runs/"+p['run']))
out.update(accepted=len(allpairs),planned=sum(item["planned"] for item in out["sets"]),positive=sum(min(d)>0 for d in allpairs),pooled_change=geo(allpairs))
assert (out["accepted"],out["planned"],out["positive"])==(1372,1373,1371)
assert [round(s['change'],2) for s in out['sets']]==[2.11,0.95,-1.17,2.44]
(Path(sys.argv[1]) if len(sys.argv) == 2 else src / 'benchmark.json').write_text(json.dumps(out,indent=2)+'\n')
