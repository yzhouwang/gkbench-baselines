"""Analysis of independently verified games; policies share both simulation and hardware budgets."""
from collections import Counter,defaultdict
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-information-penalty-20261202/bench'))
from report import first_diff,policy_times

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pct(x):return float(100*np.expm1(x))
def digest_arm(a):return {(r['id'],r['slot']):r for r in read(HERE/f'verified-{a}.json')['verified']}

def summarize(rows):
    paired=[r for r in rows if r['positive']]
    vals=defaultdict(lambda:defaultdict(list))
    for r in paired:vals[r['collection']][r['family']].append(r['log_ratio'])
    rng=np.random.default_rng(261202731)
    nboot=20000
    boots=[]
    family_parts=[]
    group_means=[]
    per={}
    for group, families in vals.items():
        vectors=list(families.values())
        means=np.array([np.mean(v) for v in vectors])
        local=np.empty((nboot,len(vectors)))
        choice=rng.integers(len(vectors),size=local.shape)
        for j,v in enumerate(vectors):
            picked=(choice==j)
            local[picked]=np.asarray(v)[rng.integers(len(v),size=(int(picked.sum()),len(v)))].mean(axis=1)
        group_means.append(float(means.mean()))
        family_parts.extend(means)
        boots.append(local)
        per[group]=dict(families=len(vectors),pairs=sum(map(len,vectors)),pct=pct(means.mean()),ci_pct=[pct(x) for x in np.quantile(local.mean(axis=1),[.025,.975])])
    booth=np.mean([b.mean(axis=1) for b in boots],axis=0)
    family_boot=np.concatenate(boots,axis=1).mean(axis=1)
    return dict(pairs=len(rows),families=len(set(r['family'] for r in rows)),positive_pairs=len(paired),nonpositive=len(rows)-len(paired),
        pct=pct(np.mean(group_means)),ci_pct=[pct(x) for x in np.quantile(booth,[.025,.975])],by_collection=per,
        all_families_equal_pct=pct(np.mean(family_parts)),all_families_equal_ci_pct=[pct(x) for x in np.quantile(family_boot,[.025,.975])],
        raw_mean_delta=float(np.mean([r['draw_score']-r['reference_score'] for r in rows])),
        wins=sum(r['draw_score']>r['reference_score'] for r in rows),ties=sum(r['draw_score']==r['reference_score'] for r in rows),losses=sum(r['draw_score']<r['reference_score'] for r in rows),
        median_game_ratio_pct=pct(np.median([r['log_ratio'] for r in paired])))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--reference',choices=('fan','fan8k','fan12k'),default='fan');args=ap.parse_args()
    arms=('draw',args.reference)
    audits={arm:digest_arm(arm) for arm in arms}
    for arm in arms:
        assert read(HERE/f'verified-{arm}.json')['panel_sha']==sha(HERE/'panel.json')
    panel=read(HERE/'panel.json')['questions']
    docs=defaultdict(list);rows=[];stats=Counter()
    hosts=set()
    for q in panel:
        for slot,seed in enumerate(q['seeds']):
            k=q['id'],slot
            if not all(k in a for a in audits.values()):continue
            games={}
            for arm in arms:
                p=HERE/'receipts/wall'/arm/q['id']/f'{slot}.json';a=audits[arm][k]
                assert a['receipt_sha']==sha(p) and a['seed']==seed
                games[arm]=d=read(p);docs[arm].append(d);hosts.add(d['host'])
            l,r=games['draw'],games[args.reference]
            assert l['seed']==r['seed'] and l['kernel_sha256']==r['kernel_sha256'] and l['host']==r['host']
            for move in l['moves']:
                stats.update(move['metrics'].get('info_price',{}))
            ca,cb=[sum(m['metrics'].get('policy_cpu_seconds',0.) for m in d['moves']) for d in (l,r)]
            row={k:q[k] for k in ('collection','family','id','plan','round','previous_targeted_panel','previous_unit_price_drift')}
            pos=min(l['score'],r['score'])>0
            row.update(slot=slot,seed=seed,draw_score=l['score'],reference_score=r['score'],positive=pos,
                       log_ratio=math.log(l['score']/r['score']) if pos else None,draw_cpu=ca,reference_cpu=cb,first_difference=first_diff(l,r))
            rows.append(row)
    cpu={a:policy_times(docs[a]) for a in arms};metric='scorer_lifetime_cpu_s' if any(c['hard'] for c in cpu.values()) else 'decision_cpu_s'
    cpupct=100*(cpu[arms[0]][metric]/cpu[arms[1]][metric]-1)
    collection_cpu={}
    for collection in sorted({r['collection'] for r in rows}):
        selected=[r for r in rows if r['collection']==collection]
        values={}
        for arm in ('draw','reference'):
            field=arm+'_cpu'
            by_family=defaultdict(list)
            for r in selected:by_family[r['family']].append(r[field])
            values[arm]=float(np.mean([np.mean(v) for v in by_family.values()]))
        values['pct']=100*(values['draw']/values['reference']-1)
        collection_cpu[collection]=values
    eq_cpu=100*(sum(v['draw'] for v in collection_cpu.values())/sum(v['reference'] for v in collection_cpu.values())-1)
    main=summarize(rows)
    groups={p:summarize([r for r in rows if r['plan']==p]) for p in sorted(set(r['plan'] for r in rows))}
    strict=summarize([r for r in rows if not r['previous_unit_price_drift']])
    summary=dict(main=main,all_prior_drift_excluded=strict,by_plan=groups,cpu=cpu,cpu_metric=metric,cpu_change_pct=cpupct,within_five_percent=abs(cpupct)<=5,collection_cpu_seconds_per_game=collection_cpu,equal_collection_decision_cpu_pct=eq_cpu,
        complete_games=sum(len(x) for x in docs.values()),verified_actions=sum(len(d['moves']) for ds in docs.values() for d in ds),
        host=sorted(hosts),changed_games=sum(r['first_difference'] is not None for r in rows),draw_mechanism=stats,
        failed={a:read(HERE/f'verified-{a}.json')['failed'] for a in arms})
    folder=HERE if args.reference=='fan' else HERE/args.reference
    folder.mkdir(exist_ok=True)
    with (folder/'scores.csv').open('w') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:main[k] for k in ('pct','ci_pct','wins','ties','losses')}),cpupct)

if __name__=='__main__':main()
