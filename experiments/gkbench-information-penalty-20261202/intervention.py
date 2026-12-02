"""First changed action for every preselected game, under a common public FanBudget continuation."""
import argparse
import concurrent.futures
import hashlib
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
for d in ("gkbench-replan-ablation-20261202","gkbench-public-continuation-20261202/planner","gkbench-baselines-release/algorithms",
          "gkbench-six-20261201/fairjudge","gkbench-p3-full-20261201"):
    sys.path.insert(0,str(ROOT/d))
import referee_trial as trial
import fairjudge as fj
import order_audit
from gkbench.referee import Referee
from gkbench import engine

DOMAIN="r67-recycle-penalty-first-change-v1"
BENCH=HERE/"bench"
OUT=HERE/"first-change"
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    part=p.with_name(p.name+f".{os.getpid()}.tmp")
    part.write_text(json.dumps(data,ensure_ascii=False,sort_keys=True)+"\n");part.replace(p)

def at_branch(q,slot):
    paths=[BENCH/"receipts/wall"/arm/q["id"]/f"{slot}.json" for arm in ("on","off")]
    data=[read(p) for p in paths]
    assert all(d["seed"]==q["seeds"][slot] and d["finished"] for d in data)
    move_lists=[[m["action"] for m in d["moves"]] for d in data]
    ref=Referee(trial.question(q["id"]),q["seeds"][slot])
    i=0
    for a,b in zip(*move_lists):
        if a!=b:break
        ref.step(tuple(a));i+=1
    if ref.finished:
        assert len(move_lists[0])==len(move_lists[1])==i
        return ref,None
    assert i<min(map(len,move_lists))
    actions={tag:move_lists[k][i] for k,tag in enumerate(("on","off"))}
    assert actions["on"]!=actions["off"] and all(tuple(a) in ref.legal() for a in actions.values())
    return ref,dict(choices=actions,i=i,screen=trial.digest(ref.obs()),source_sha=[sha(p) for p in paths],source=paths[0])

def job(pars):
    q,slot,index,verify=pars
    trial.setup()
    key=f"{q['id']}-{slot}"
    path=OUT/key/f"{index}.json"
    ref,info=at_branch(q,slot)
    if info is None:
        if verify: assert read(path)["identical"] is True
        else:write(path,dict(key=key,suffix=index,identical=True,scores=None))
        return key,index,0
    if index<0:actual=fj.as_true_game(ref,ref.battle.session.clone());flags=None
    else:
        flags=order_audit.audit_game(str(info["source"]),{info["i"]},DOMAIN+key)[info["i"]]
        fj._PINS={key:[(c["number"],c["end"]) for c in flags["cards"] if c["pinned"]]}
        actual=fj.sampled_deck(ref,key,index,DOMAIN)
    assert trial.digest(actual.obs())==info["screen"]
    if verify:
        saved=read(path)
        assert saved['deck_hash']==fj.deck_hash(actual) and saved['screen']==info['screen']
        assert saved["source_sha"]==info["source_sha"] and saved["choices"]==info["choices"]
        steps=0
        for arm,t in saved["runs"].items():
            copy=fj.as_true_game(actual,actual.battle.session.clone())
            assert t["moves"][0]==info["choices"][arm]
            for a in t["moves"]:
                assert tuple(a) in copy.legal()
                copy.step(tuple(a));steps+=1
            assert copy.finished and copy.score==t["score"]==saved["scores"][arm]
        return key,index,steps
    order=["on","off"] if (slot+index)%2 else ["off","on"]
    runs={arm:trial.public_tail(fj.as_true_game(actual,actual.battle.session.clone()),tuple(info["choices"][arm]),0,2,10.)
          for arm in order}
    info.pop("source")
    write(path,dict(**info,key=key,suffix=index,identical=False,order_audit=flags,deck_hash=fj.deck_hash(actual),
                    scores={a:r["score"] for a,r in runs.items()},runs=runs))
    return key,index,0

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("stage",choices=["play","verify"]);ap.add_argument("--conditional",type=int,default=4)
    ap.add_argument("--workers",type=int,default=2)
    a=ap.parse_args(); verify=a.stage=="verify"
    if verify:
        orig=Path(os.environ["GKMS_ROOT"])/"GakumasCLI/native/build/libgkmscore.dylib"
        os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(orig)
        assert trial.setup()==orig.resolve()
    qs=read(BENCH/"panel.json")["questions"]
    assert len(qs)==10
    jobs=[];failed=[]
    for i in range(-1,a.conditional):
        for q in qs:
            for slot in (0,1):
                if not all((BENCH/"receipts/wall"/arm/q["id"]/f"{slot}.json").exists() for arm in ("on","off")):
                    if i==-1:failed.append((q["id"],slot))
                    continue
                if verify or not (OUT/f"{q['id']}-{slot}"/f"{i}.json").exists():jobs.append((q,slot,i,verify))
    results=[]
    with concurrent.futures.ProcessPoolExecutor(a.workers,mp_context=mp.get_context("spawn")) as pool:
        for f in concurrent.futures.as_completed([pool.submit(job,j) for j in jobs]):
            results.append(f.result());print(results[-1],flush=True)
    if verify:
        write(OUT/"stock-audit.json",dict(scored_deals=20-len(failed),missing_games=failed,
             records=len(results),moves=sum(r[2] for r in results),kernel_sha=sha(orig)))
if __name__=="__main__":main()
