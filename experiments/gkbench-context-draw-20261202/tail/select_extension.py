import random
from common import *

def main():
    assert HERE.name=='extension'
    source.init()
    olds=read(PAST/'labels/manifest.json')['questions']
    seen={x['seed'] for x in read(PAST/'examples/cases.json')}
    seen.update(s for q in olds+read(PAST/'bench/panel.json')['questions'] for s in q['seeds'])
    excluded={json.loads(l)['public_hash'] for l in (PAST/'labels/pairs.jsonl').open()}
    cases=[]
    for q in olds:
        if q['split']!='dev': continue
        for attempt in range(60):
            seed=int(hashlib.sha256(f"draw-tail-family-natural-v1/{q['id']}/{attempt}".encode()).hexdigest()[:16],16)%(2**31-2)+1
            assert seed not in seen;seen.add(seed)
            ref=Referee(source.config(q['id']),seed);b=ref.battle;moves=[]
            while not b.finished:
                visible,a=source.policy(b);i=b.steps
                w=source.instrument(b,a);n,k=w.n,w.k
                if n and k<n and visible['exam']['limit']-visible['exam']['turn']>=2:
                    rng=random.Random(f"draw-tail-family-slots-v1/{q['id']}/{seed}/{i}")
                    x,y=rng.randrange(k),rng.randrange(k,n)
                    strings=b.session._round.strings
                    cards=[dict(id=strings[w.id[z]],u=w.up[z]) for z in (x,y)]
                    digest=source.digest(source.enc(visible))
                    if cards[0]['id']!=cards[1]['id'] and digest not in excluded:
                        prefix=f"prefixes/{q['family']}.json"
                        write(HERE/prefix,dict(moves=moves,seed=seed,attempt=attempt))
                        cases.append(dict(id=q['id'],family=q['family'],plan=q['plan'],collection=q['collection'],
                              seed=seed,decision=i,action=a,public_hash=digest,turn=visible['exam']['turn'],
                              turn_limit=visible['exam']['limit'],k=k,pool=sorted(w.before[:n]),
                              a_slot=w.before[x],b_slot=w.before[y],a_card=cards[0],b_card=cards[1],prefix_file=prefix))
                        break
                moves.append(a)
            if cases and cases[-1]['family']==q['family']:break
        assert cases[-1]['family']==q['family']
    assert len(cases)==len({c['family'] for c in cases})==8
    assert set(c['plan'] for c in cases)=={'PLAN1','PLAN2','PLAN3'}
    path=HERE/'cases.json'
    if path.exists(): assert read(path)==cases or source.enc(read(path))==source.enc(cases)
    else: write(path,cases)
    print(sha(path))
if __name__=='__main__':main()
