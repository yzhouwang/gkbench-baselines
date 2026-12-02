"""Audit input coverage before scoring, including a change to the private suffix."""
from run import *
from public_2b import prompt

def main():
    source.init()
    results = []
    for j in panel():
        s=state(j)
        for side in ('a','b'):
            r=restore(s['case'],s[side])
            p=prompt(r.obs(),r.loadout_public)
            shadow=r.battle.clone()
            shadow.session.edit(lambda v:v.deck.deck.reverse())
            shadow.session.deck.rng.state=27
            o=shadow.obs() | {'i':r.decisions}
            assert r.obs()==o
            assert prompt(o,r.loadout_public)==p
            assert len(p['options'])==len(r.legal())
            results.append(dict(id=j['id'],slot=j['slot'],side=side,prompt_sha=publichash(p),
                                bytes=len(source.enc(p)),expected_actions=len(r.legal())))
    write(OUT/'public-inputs.json',dict(rows=results,prompt_sha=sha(OUT.parent/'public_2b.py')))
    print(len(results),'start prompts stable under hidden deck and RNG replacement')

if __name__=='__main__':main()
