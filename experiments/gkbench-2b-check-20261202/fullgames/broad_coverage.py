from common import *
sys.path.insert(0,str(HERE.parent))
from public_2b import prompt
def main():
    setup()
    select=read(HERE/'selection.json')
    qmap={q['id']:q for q in read(PANEL)['questions']}
    rows=[]
    for job in select['alltypes']:
        q=qmap[job['q']];slot=job['slot']
        ref=referee(q,slot)
        old=read(PREVIOUS/'greedy/receipts'/q['id']/f'{slot}.json')
        n=0
        for move in old['moves']:
            obs=ref.obs()
            if len(obs['legal'])>1:
                p=prompt(obs,ref.loadout_public)
                assert len(p['options'])==len(obs['legal'])
                n+=1
            ref.step(tuple(move['action']))
        assert ref.finished and ref.score==old['score']
        rows.append(dict(q=q['id'],slot=slot,free=n,plan=q['plan'],reference='greedy'))
    write(HERE/'coverage.json',dict(source=digest(HERE.parent/'public_2b.py'),rows=rows))
    print(len(rows),sum(r['free'] for r in rows))
if __name__=='__main__': main()
