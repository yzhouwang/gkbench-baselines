"""Sequential paired timing on a predeclared six-family subset; exclude repeats from primary score."""
import argparse
import hashlib
import sys
import run

def picks():
    qs=run.read(run.PANEL)['questions']
    selected=[]
    for i,t in enumerate(sorted({q['specialty'] for q in qs})):
        group=[q for q in qs if q['specialty']==t and q['host']==('mac' if i%2==0 else 'lan')]
        selected.append(min(group,key=lambda q:hashlib.sha256(('fan-solo-v1/'+q['id']).encode()).hexdigest()))
    return selected

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--host',required=True,choices=('mac','lan'))
    a=ap.parse_args()
    for i,q in enumerate(picks()):
        if q['host']!=a.host:continue
        for arm in (('fan','challenger') if (i//2)%2==0 else ('challenger','fan')):
            out=run.HERE/'solo'
            if not(out/'wall'/arm/q['id']/'0.json').exists():
                run.one((q,0,arm,'wall',2,out))
                print('completed',q['id'],arm,flush=True)

if __name__=='__main__':main()
