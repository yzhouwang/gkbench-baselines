"""Report measured score and process CPU under equal fixed per-game and per-move caps."""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'gkbench-draw-value-20261202/bench'))
from analyze import summarize
ARMS=('fan','draw','context')
def read(p):return json.loads(p.read_bytes())
def main():
    panel=read(HERE.parent/'panel.json')['questions']
    summaries={a:Counter() for a in ARMS}
    audits={a:{v['id']:v for v in read(HERE/f'verified-{a}.json')['verified']} for a in ARMS}
    rows=[]
    for q in panel:
        row={k:q[k] for k in ('id','plan','family','collection')}
        for a in ARMS:
            path=HERE/'receipts/wall'/a/q['id']/'0.json'
            game=read(path); cert=audits[a][q['id']]
            assert hashlib.sha256(path.read_bytes()).hexdigest()==cert['receipt_sha']
            assert q['seeds'][0]==game['seed']==cert['seed'] and cert['score']==game['score']
            row['seed']=game['seed']; row[a+'_score']=game['score']
            m=summaries[a];cpu=0.
            for move in game['moves']:
                v=move['metrics'];c=v['policy_cpu_seconds'];cpu+=c
                m['moves']+=1
                m['max_move_cpu_s']=max(c,m['max_move_cpu_s'])
                m['move_overshoot_s']+=max(0,c-v['cpu_allowance'])
                for flag in ('cutoff','wall_guard','cpu_guard','exhausted_game'):m[flag]+=bool(v.get(flag))
            m['decision_cpu_s']+=cpu;m['game_overrun_s']+=max(0,cpu-25.)
            m['max_game_cpu_s']=max(cpu,m['max_game_cpu_s']);m['lifetime_s']+=game['child_process_cpu']
            row[a+'_cpu']=cpu
        rows.append(row)
    with (HERE/'scores.csv').open('w') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    contrasts={}
    for a,b in [('context','fan'),('context','draw'),('draw','fan')]:
        cells=[]
        for r in rows:
            x,y=r[a+'_score'],r[b+'_score']
            cells.append(dict(r,draw_score=x,reference_score=y,positive=min(x,y)>0,
                              log_ratio=math.log(x/y) if min(x,y)>0 else None))
        stats=summarize(cells);stats['actual_cpu_pct']=100*(summaries[a]['decision_cpu_s']/summaries[b]['decision_cpu_s']-1)
        contrasts[a+'/'+b]=stats
    result=dict(contrasts=contrasts,costs=summaries,rules=67,paired_openings=len(rows),note='Reuse of slot zero of the full panel. Counterbalanced arm order with identical upper allowances.')
    (HERE/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    for k,v in contrasts.items():print(k,v['pct'],v['ci_pct'],v['actual_cpu_pct'])
if __name__=='__main__':main()
