"""Explain realized positive and negative training suffixes from the referee's public history."""
from pathlib import Path
import json
import os
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p3-full-20261201'))
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install

def run():
    engine.setup()
    install()
    tables=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/ro/master/tables'
    names={}
    for name in ['ProduceCard','ProduceDrink']:
        for s in (tables/f'{name}.jsonl').open():
            item=json.loads(s)['decoded']
            if item.get('name'):names[(item['id'],item.get('upgradeCount',0))]=item['name']
    docs=[json.loads(p.read_bytes()) for p in (HERE/'training-guarded').glob('*/*.json')]
    docs.sort(key=lambda d:d['score']/d['baseline'])
    output=[]
    for d in docs[:2]+docs[-2:]:
        q=d['qid']; slot=d['slot']
        label=json.loads((ROOT/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/q/f'{slot}.json').read_bytes())
        baseline=[tuple(x['action']) for x in label['moves']]
        new=[tuple(a) for a in d['moves']]
        fork=next(i for i,(a,b) in enumerate(zip(new,baseline)) if a!=b)
        load=json.loads((ROOT/'gkbench-p3-full-20261201/questions'/f'{q}.json').read_bytes())
        trace={}
        for method,moves in [('FanBudget',baseline),('Validated',new)]:
            ref=Referee(load,d['seed'])
            rows=[]
            for i,a in enumerate(moves):
                obs=ref.obs()
                if a[0]=='play':
                    item=obs['hand'][a[1]]; name=names.get((item['id'],item.get('u',0)),item['id'])
                elif a[0]=='drink':
                    key=obs['drinks'][a[1]]; name=names.get((key,0),key)
                else:name='end'
                prev=obs['num']['score']; turn=obs['exam']['turn']
                ref.step(a)
                if i>=fork:
                    rows.append({'turn':turn,'action':a,'name':name,'score':ref.score,'immediate':ref.score-prev})
            assert ref.finished
            trace[method]=rows
        m=d['suffix'][fork-d['shared_prefix']]
        output.append(dict(qid=q,slot=slot,fork=fork,fan=d['baseline'],challenger=d['score'],
                    gain_percent=100*(d['score']/d['baseline']-1),
                    forecast_public_log_gain=m.get('public_gain'),forecast_gnrpa_log_gain=m.get('discovery_gain'),
                    trace=trace))
    (HERE/'examples.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
    print([(x['qid'],x['slot']) for x in output])

if __name__=='__main__':
    run()
