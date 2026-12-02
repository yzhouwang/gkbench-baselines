"""Reconstruct all three contrasts from independently stock-replayed whole games."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OLD=ROOT/'gkbench-draw-value-20261202'
sys.path.insert(0,str(OLD/'bench'))
from analyze import first_diff,policy_times,summarize
ARMS=('fan','draw','context')
PAIRS=(('context','fan'),('context','draw'),('draw','fan'))
read=lambda path:json.loads(path.read_bytes())
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
STUDY=HERE/'panel.json'

def contrasts(rows, a,b):
    cells=[]
    for r in rows:
        l,n=(r[arm+'_score'] for arm in (a,b))
        cells.append(dict(r, draw_score=l,reference_score=n,positive=min(l,n)>0,
                        log_ratio=math.log(l/n) if min(l,n)>0 else None))
    return summarize(cells)

def main():
    qs=read(STUDY)['questions']
    models=read(OLD/'labels/manifest.json')['questions']
    old_qs=read(OLD/'bench/panel.json')['questions']
    def families(qs):return {q['family'] for q in qs}
    def seeds(qs):return {s for q in qs for s in q['seeds']}
    assert not families(qs)&families(models) and families(qs)==families(old_qs)
    assert not seeds(qs)&(seeds(models)|seeds(old_qs))
    shared=None
    audits={}
    failures={}
    complete={}
    for arm in ARMS:
        one=read(HERE/f'verified-{arm}.json')
        freeze=read(HERE/f'{arm}-freeze.json')
        if shared is not None: assert all(freeze[k]==v for k,v in shared.items())
        else: shared=freeze
        assert one['panel_sha']==sha(STUDY) and one['manifest_sha']==sha(HERE/f'{arm}-freeze.json')
        audits[arm]={(r['id'],r['slot']):r for r in one['verified']}
        failures[arm]=one['failed']
        complete[arm]=len(audits[arm])
    data={a:[] for a in ARMS}
    rows=[]
    for q in qs:
        for i,seed in enumerate(q['seeds']):
            if not all((q['id'],i) in audits[a] for a in ARMS):
                continue
            row={k:q[k] for k in ('id','family','collection','plan','previous_targeted_panel','previous_unit_price_drift')}
            row.update(slot=i,seed=seed)
            rec={}
            for a in ARMS:
                path=HERE/'receipts/wall'/a/q['id']/f'{i}.json'
                v=audits[a][(q['id'],i)]
                assert v['seed']==seed and sha(path)==v['receipt_sha']
                rec[a]=d=read(path)
                assert d['id']==q['id'] and d['score']==v['score']
                data[a].append(d)
                row[a+'_score']=d['score']
                row[a+'_cpu']=sum(m['metrics'].get('policy_cpu_seconds',0) for m in d['moves'])
            for key in ('host','host_cpus','threads','runtime','sources','kernel_sha256','scope_sha256','seed'):
                assert all(d[key]==rec['fan'][key] for d in rec.values())
            for a,b in PAIRS:row[f'{a}_{b}_first_move_diff']=first_diff(rec[a],rec[b])
            rows.append(row)
    with (HERE/'scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    costs={a:policy_times(ds) for a,ds in data.items()}
    out={}
    for a,b in PAIRS:
        allc=contrasts(rows,a,b)
        metric='scorer_lifetime_cpu_s' if costs[a]['hard'] or costs[b]['hard'] else 'decision_cpu_s'
        cpu_ratio=100*(costs[a][metric]/costs[b][metric]-1)
        changed=sum(r[f'{a}_{b}_first_move_diff'] is not None for r in rows)
        out[f'{a}/{b}']={'main':allc,'cost_metric':metric,'cpu_change_pct':cpu_ratio,'changed_games':changed,
                        'predeclared_gate':allc['pct']>=2 and allc['ci_pct'][0]>0 and abs(cpu_ratio)<=5,
                        'within_five_percent':abs(cpu_ratio)<=5,
                        'by_plan':{k:contrasts([r for r in rows if r['plan']==k],a,b) for k in sorted({r['plan'] for r in rows})},
                        'fully_counterbalanced_slots':contrasts([r for r in rows if r['slot']>=2],a,b)}
    summary=dict(complete=complete,failures=failures,actions=sum(x['moves'] for v in audits.values() for x in v.values()),
                    families=len(families(qs)),new_seeds=len(seeds(qs)),overlap_training_families=0,
                    first_used_family_count=0,new_family_to_label_fit=len(qs),
                    sectors=list(sorted({q['collection'] for q in qs})),stock_kernel_sha=read(HERE/'verified-context.json')['stock_sha'],
                    host=data['fan'][0]['host'],cpus=data['fan'][0]['host_cpus'],costs=costs,contrasts=out)
    (HERE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    for name,c in out.items():print(name,c['main']['pct'],c['main']['ci_pct'],c['cpu_change_pct'])

if __name__=='__main__':main()
