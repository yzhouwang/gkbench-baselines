from hashlib import sha256
from pathlib import Path
import collections,json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def read(path):return json.loads(path.read_bytes())

def main():
    prior=set()
    for path in ROOT.glob('gkbench-*/**/panel.json'):
        if path==HERE/'panel.json':continue
        data=read(path)
        if isinstance(data,dict):
            for tab in [data.get('questions',[])]+list(data.get('split',{}).values()):
                if isinstance(tab,list):
                    for q in tab:
                        if isinstance(q,dict):prior.update(q.get('seeds',[]))
    questions=[]
    for name in ('fanbench','fanreplica'):
        for entry in read(HERE.parent/name/'panel.json')['questions']:
            q=dict(entry);q['previous_panel']=name
            q['seeds']=[int.from_bytes(sha256(f'calibrated-draw-price-20261202-v1/{q["id"]}/{i}'.encode()).digest()[:8],'big')%(2**31-2)+1 for i in range(2)]
            assert len(set(q['seeds']))==2 and not prior.intersection(q['seeds']);prior.update(q['seeds']);questions.append(q)
    assert len({q['family'] for q in questions})==35
    assert sorted(collections.Counter(q['collection'] for q in questions).values())==[7]*5
    tr=read(HERE.parent/'value/training.json')['train_families']
    dev=read(ROOT/'gkbench-replan-ablation-20261202/games/panel.json')['questions']
    assert not ({q['family'] for q in questions} & (set(tr)|{q['family'] for q in dev}))
    result={'rules':67,'slope':0.12203969855314946,'questions':questions}
    path=HERE/'panel.json'
    if path.exists():assert read(path)==result
    else:path.write_text(json.dumps(result,indent=2)+'\n')
    print(sha256(path.read_bytes()).hexdigest())
if __name__=='__main__':main()
