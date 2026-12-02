import hashlib
from common import *

def main():
    source.init()
    extension=HERE.name=='extension'
    cases_file=HERE/'cases.json' if extension else PAST/'examples/cases.json'
    cases=read(cases_file)
    domain='eight-family-tail-crossover-rules67-v1' if extension else 'tail-crossover-rules67-v1'
    known={r['rng'] for s in read(PAST/'examples/paired.json') for r in s['rows']}
    manifest=[]
    for case in cases:
        ref=original(case);b=ref.battle
        assert list(source.policy(b)[1])==case['action']
        trials=0
        for i in range(50000):
            seed=int.from_bytes(hashlib.sha256(f"{domain}/{case['id']}/{i}".encode()).digest()[:4],'big') or 1
            assert seed not in known
            natural=b.clone();set_rng(natural,seed);swap=natural.clone()
            action=tuple(case['action'])
            witness=source.instrument(natural,action)
            order=list(witness.before[:witness.n])
            if sorted(order)!=case['pool'] or witness.k!=case['k']:
                continue
            apos,bpos=[order.index(case[t]) for t in ('a_slot','b_slot')]
            if (apos<witness.k)==(bpos<witness.k):
                continue
            strings=natural.session._round.strings
            if any((strings[witness.id[pos]],witness.up[pos])!=(case[key]['id'],case[key]['u']) for key,pos in [('a_card',apos),('b_card',bpos)]):
                continue
            inside, outside=sorted((apos,bpos))
            w=source.instrument(swap,action,(inside,outside))
            assert w.rng_after==witness.rng_after and list(w.before[:w.n])==order
            new_order=order.copy();new_order[inside],new_order[outside]=new_order[outside],new_order[inside]
            assert list(w.after[:w.n])==new_order
            a_natural=apos<witness.k
            arms={'a':pack(natural if a_natural else swap),'b':pack(swap if a_natural else natural)}
            name=f"{case['id']}/{trials}.json"
            write(HERE/'states'/name,dict(case=case,slot=trials,stream_index=i,rng=seed,a_natural=a_natural,
                                          inside=inside,outside=outside,**arms))
            manifest.append(dict(id=case['id'],slot=trials,path=name,sha=sha(HERE/'states'/name)))
            trials+=1
            if trials==8: break
        assert trials==8
    write(HERE/'manifest.json',dict(domain=domain,design=sha(HERE/'design.md'),
          cases=sha(cases_file),public_checkpoints=[c['public_hash'] for c in cases],jobs=manifest))
    print('sealed',len(manifest),sha(HERE/'manifest.json'))
if __name__=='__main__': main()
