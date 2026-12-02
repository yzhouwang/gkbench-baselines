"""Replay observed Stardust decisions in the frozen panel; this is descriptive, without counterfactual labels."""
import json
from pathlib import Path
from gkbench import engine
from gkbench.referee import Referee
import run

CID='p_card-02-men-3_004'
def main():
    engine.setup()
    rows=[]
    for q in run.read(run.PANEL)['questions']:
        cfg=run.runner.P3/'questions'/f"{q['id']}.json"
        if CID not in cfg.read_text():
            continue
        for slot,seed in enumerate(q['seeds']):
            for arm in run.ARMS:
                rec=run.read(run.HERE/'receipts/wall'/arm/q['id']/f'{slot}.json')
                ref=Referee(run.read(cfg),seed)
                opportunities=[];plays=[]
                for i,m in enumerate(rec['moves']):
                    obs=ref.obs();action=tuple(m['action'])
                    star=[a for a in map(tuple,obs['legal']) if a[0]=='play' and obs['hand'][a[1]]['id']==CID]
                    if star:
                        opportunities.append((i,obs['exam']['turn']))
                    if action in star:
                        plays.append((i,obs['exam']['turn']))
                    ref.step(action)
                assert ref.finished and ref.score==rec['score']
                rows.append(dict(q=q['id'],slot=slot,arm=arm,score=ref.score,opportunities=opportunities,plays=plays))
    run.ORIGINAL_WRITE(run.HERE/'stardust.json',dict(card=CID,rows=rows))
    for arm in run.ARMS:
        print(arm,[(r['slot'],len(r['opportunities']),[x[1] for x in r['plays']]) for r in rows if r['arm']==arm])

if __name__=='__main__':
    main()
