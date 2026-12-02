"""A single LAN game at a time. Pick the first LAN question ID per specialty and use slot zero."""
from datetime import datetime
import run

def picks():
    qs=run.read(run.PANEL)['questions']
    return [min((q for q in qs if q['specialty']==t and q['host']=='lan'),key=lambda q:q['id'])
            for t in sorted({q['specialty'] for q in qs})]

def main():
    cutoff=datetime.fromisoformat(run.read(run.PANEL)['cutoff']).timestamp()
    from time import time
    if time()>=cutoff-240:return
    for i,q in enumerate(picks()):
        for arm in (('fan','challenger') if i==0 else ('challenger','fan')):
            if time()>=cutoff: return
            out=run.HERE/'solo'
            if not(out/'wall'/arm/q['id']/'0.json').exists():
                print('begin',q['id'],arm,flush=True)
                run.one((q,0,arm,'wall',2,out))
                print('completed',q['id'],arm,flush=True)
if __name__=='__main__':main()
