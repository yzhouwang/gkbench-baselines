from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import json
import multiprocessing
import os
import time

from g3a import HERE,ROOT,agent,sha,EXPECTED

PANEL=HERE.parent/"bench/panel.json"
def read(p): return json.loads(p.read_bytes())
def write(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n")
    tmp.replace(p)

def one(q,slot):
    from gkbench.referee import Referee
    policy=agent()
    policy.reset()
    config=ROOT/"gkbench-p3-full-20261201/questions"/f"{q['id']}.json"
    assert sha(config)==q["sha256"]
    p=HERE/"greedy"/q["id"]/f"{slot}.json"
    ref=Referee(read(config),q["seeds"][slot]); moves=[]
    while not ref.finished:
        start=time.process_time_ns()
        obs=ref.obs()
        probs=policy.probabilities(obs)
        action=tuple(obs["legal"][probs.index(max(probs))])
        cpu=(time.process_time_ns()-start)*1e-9
        ref.step(action)
        moves.append(dict(action=action,cpu=cpu,legal=len(obs["legal"])))
    write(p,dict(id=q["id"],slot=slot,seed=q["seeds"][slot],score=ref.score,moves=moves,
                 panel=sha(PANEL),run=sha(HERE/"run_greedy.py"),model=EXPECTED,policy=sha(HERE/"g3a.py")))
    return ref.decisions

def main():
    q=read(PANEL)["questions"]
    with ProcessPoolExecutor(2,mp_context=multiprocessing.get_context("spawn")) as pool:
        futures=[pool.submit(one,r,s) for r in q for s in range(6)]
        for i,f in enumerate(as_completed(futures),1):
            f.result()
            if i%30==0: print(i,flush=True)
    print("complete",len(futures))

if __name__=="__main__": main()
