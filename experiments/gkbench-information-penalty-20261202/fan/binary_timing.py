"""Warm separate processes for stock-kernel FanBudget and the priced binary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;ROOT=STUDY.parent
sys.path[:0]=[str(STUDY),str(ROOT/'gkbench-baselines-release/algorithms'),str(ROOT/'gkbench-p3-full-20261201')]

def worker(tag):
    from calibrate import read,scenarios
    from gkbench import engine
    from gkbench.referee import Referee
    from npc_runtime import install
    from ghl_fan_budget import FanBudget
    from fan_price import FanPriceOn
    engine.setup();install()
    algo=FanPriceOn(threads=2) if tag=='on' else FanBudget(threads=2)
    ss=[]
    for j,(q,r,i) in enumerate(scenarios()):
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"),r['seed'])
        for x in r['moves'][:i]:ref.step(tuple(x['action']))
        w=ref.sample_world(random.Random(f"direct-fan-audit/{q['id']}/{i}"))
        ctx=SimpleNamespace(obs=ref.obs(),worlds=lambda n,w=w:[w.clone()] if n==1 else [],deadline=None,budget=0.,record_incumbent=lambda a:None)
        bank=128 if j in (1,3,5) else r['moves'][i]['metrics'].get('initial_credit',0)
        ss.append((q['id'],ctx,bank))
    source=Path(str(engine.native()[0].lib._name))
    print(json.dumps(dict(ready=True,kernel=source.name,sha=hashlib.sha256(source.read_bytes()).hexdigest())),flush=True)
    for line in sys.stdin:
        idx=int(line);qid,ctx,bank=ss[idx];algo.bank=bank
        start=time.process_time();wall=time.monotonic()
        d=algo.decide(ctx)
        print(json.dumps(dict(id=qid,arm=tag,action=d.action,root_values=d.meta['root_values'],
                   cpu=time.process_time()-start,wall=time.monotonic()-wall)),flush=True)

def main():
    from contextlib import ExitStack
    from collections import Counter
    with ExitStack() as stack:
        procs={};headers={};rows=[];tot=Counter()
        for tag,kernel in [('stock',ROOT/'gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib'),('on',STUDY/'native/libgkmscore-info.dylib')]:
            env={**os.environ,'GKMSCLIGPU_LIB':str(kernel),'UINET_NATIVE_LIB':str(kernel)}
            proc=subprocess.Popen([sys.executable,__file__,tag],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            stack.callback(proc.terminate);procs[tag]=proc;headers[tag]=json.loads(proc.stdout.readline())
            assert headers[tag]['kernel']==kernel.name
        parity=json.loads((HERE/'parity.json').read_bytes())
        def run(j,tag):
            p=procs[tag];p.stdin.write(str(j)+'\n');p.stdin.flush()
            row=json.loads(p.stdout.readline())
            ref=parity['rows'][j]['arms']['baseline' if tag=='stock' else 'on']
            assert row['action']==ref['action'] and row['root_values']==ref['stats']['root_values']
            return row
        for tag in procs:run(0,tag)
        for j in range(10):
            order=('on','stock') if j%2==0 else ('stock','on')
            for tags in (order,order[::-1]):
                for tag in tags:
                    row=run(j,tag);rows.append(row);tot[tag]+=row['cpu']
        doc=dict(headers=headers,cpu=dict(tot),ratio=tot['on']/tot['stock'],rows=rows)
        (HERE/'binary-timing.json').write_text(json.dumps(doc,indent=2)+'\n')
        print(dict(tot),doc['ratio'])
if __name__=='__main__':
    worker(sys.argv[1]) if len(sys.argv)>1 else main()
