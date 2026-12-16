"""Allocate once per set, play its hidden deals, and reconcile the public board."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import statistics
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
SDK = Path.home() / "ghl/gkbench-full-20261201/sdk"
QUESTIONS = SDK.parent / "gkbench-p3-full-20261201/questions"
OUT = HERE / "official"
SITE = "https://gakumas.wiki"
SPEC = str(HERE / "iris.py") + ":Iris"
sys.path.append(str(Path.home() / "ghl/fairjudge-20261202/venv/lib/python3.12/site-packages"))
sys.path.append(str(Path.home() / "ghl/mainwheel/venv/lib/python3.12/site-packages"))

import run_hosted as sdk
from gkbench.client import _client
from gkbench.referee import Referee
from gkbench.runner import play_episode
from iris import Iris, NAME

def read(path):
    return json.loads(path.read_bytes())

WORKERS=int(os.environ.get('IRIS_WORKERS',12))

def check():
    assert __debug__ and platform.node() == os.environ['IRIS_EXPECTED_HOST']
    manifest = read(HERE/'sources.json')
    for src,digest in manifest.items():
        assert sha256((HERE.parent/src).read_bytes()).hexdigest()==digest, src
    print('verified',len(manifest),'dependency hashes',flush=True)
    assert sha256(Path(os.environ["GKMSCLIGPU_LIB"]).read_bytes()).hexdigest() == '18fdb5a9775ac785a4ede1a56fff9903c699e8bc4902e082348915dbc96be1f1'

def init_worker(spec,site):
    ordinal=(multiprocessing.current_process()._identity[0]-1)%WORKERS
    os.sched_setaffinity(0,{2*ordinal})
    sdk.init_worker(spec,site)
    sdk.POLICY.prepare()

def prepare(scopes):
    os.sched_setaffinity(0,{0})
    desc=sdk.identity(SPEC)
    assert desc["name"]==desc["about"]["family_name"]==NAME and desc["params"]["gate"]=="lin_greedy"
    model=sdk.algos.make(SPEC)
    model.prepare()
    assert model.actor.arm=='gate'
    mix=HERE.parent/'gkbench-hif-mix-routed-20261214'
    observations=[]
    for idx in [40,5,1]:
        r=read(HERE.parent/'gkbench-multitail-20261214/out'/f'{idx:04}-lin_greedy.json')
        q=r['question']
        assert q in scopes['hif']['ids']
        ep=play_episode(dict(id=q,set='hif',family=r['family'],loadout=read(mix/'questions'/(q+'.json'))),
                dict(index=r["slot"],seed=r["seed"],split='practice'),model,10.,keep_obs=False)
        assert ep["final"]["finished"] and not ep["err"], ep["err"]
        assert [s["action"] for s in ep['steps']]==r["actions"] and ep['final']['score']==r['score'], (q,ep['final']['score'],r['score'])
        for s in ep["steps"]: json.dumps(s["algo_meta"],allow_nan=False)
        ev=model.actor.phase.early.events
        assert [(e.get('first_hash'),e.get('pick')) for e in ev]==[(e.get('first_hash'),e.get('pick')) for e in r['events']]
        row=dict(plan=r["plan"],q=q,actions=len(ep['steps']),score=r['score'],proposals=sum(bool(e.get('proposal')) for e in ev),max_ms=max(s["step_ms"] for s in ep["steps"]))
        assert row["max_ms"]<10000 and row["proposals"]
        print("parity",row,flush=True)
        observations.append(row)
    sdk.save_json(OUT/'practice.json',dict(policy=desc,results=observations))

def lookup(c):
    board=c.get("/api/leaderboard",params=dict(set="hif",kind="template",scope="core")).raise_for_status().json()
    norm=lambda s:s.lower().replace('-','').replace(' ','')
    found=[b['run'] for b in board if b.get('by')=='yzhouwang' and any(norm(NAME) in norm(str(b.get(k))) for k in ('label','family_name','run'))]
    print('HIF core board rows',len(board),'previous Iris runs',found,flush=True)
    return found

def allocate(c,s,desc,engine):
    key=s["set"]
    path=OUT/(key+".json")
    if not path.exists():
        (OUT/"creation-started").touch(exist_ok=False)
        body=dict(set=key,label=NAME,algo="external:"+NAME,step_seconds=10,full=False,
                  only=s["ids"],seeds=s["seeds"],params=desc["params"],about=desc["about"])
        reply=c.post("/api/evals",json=body).raise_for_status().json()
        record=dict(**s,eval=reply["eval"],run=reply["run"],budget=10,server=SITE,policy=desc,engine=engine)
        sdk.save_json(path,record)
        assert len(reply["slots"])==s["places"] and {(r["id"],r["slot"]) for r in reply["slots"]}==sdk.slot_keys(record)
    record=read(path)
    assert all(record[k]==v for k,v in s.items()) and record["policy"]==desc and record["engine"]==engine
    status=c.get("/api/evals/"+record["eval"]).raise_for_status().json()
    assert status["label"] in (NAME,NAME.replace(" ","-"))
    record["label"]=status["label"]
    sdk.save_json(path,record)
    sdk.validate_status(status,record)
    print(key, SITE+"/runs/"+record["run"],flush=True)
    return record

def play(c,records):
    for attempt in range(1,5):
        pending=[]
        for r in records:
            done=sdk.progress(c,r)
            pending.extend((r,q,i) for q,i in sorted(sdk.slot_keys(r)-done.keys(),key=lambda k:(k[1],k[0])))
        if not pending:
            return
        print("pass",attempt,"pending",len(pending),flush=True)
        with ProcessPoolExecutor(WORKERS,mp_context=multiprocessing.get_context("spawn"),
                                 initializer=init_worker,initargs=(SPEC,SITE)) as pool, (OUT/"accepted.jsonl").open("a",buffering=1) as log:
            jobs={pool.submit(sdk.submit_episode,(r["eval"],q,i,10)):(r["set"],q,i) for r,q,i in pending}
            for j,f in enumerate(as_completed(jobs),1):
                name,q,i=jobs[f]
                try:
                    row=f.result()
                    assert (row["id"],row["slot"],row["finished"])==(q,i,True)
                    log.write(json.dumps(dict(set=name,**row))+"\n")
                except Exception as exc:
                    message=f"{type(exc).__name__}: {str(exc)[:350]}"
                    print("unaccepted",name,q,i,message,flush=True)
                    with (OUT/"unaccepted.jsonl").open("a") as out:
                        out.write(json.dumps(dict(set=name,id=q,slot=i,attempt=attempt,error=message))+"\n")
                if j%40==0:
                    print("processed",j,"of",len(jobs),flush=True)
        if attempt<4:
            time.sleep(3*attempt)

def audit(c,records):
    for r in records:
        done=sdk.progress(c,r)
        missing=sorted(sdk.slot_keys(r)-done.keys())
        run=c.get("/api/runs/"+r["run"]).raise_for_status().json()
        assert (run["by"],run["mode"],run["privileged"],run["sees"],run["family_name"],run["rules"],run["step_seconds"])==(
            "yzhouwang","hosted",False,"screen",NAME,67,10)
        assert run["params"]==r["policy"]["params"] and run["set"]==r["set"]
        eps=run["episodes"]
        assert len(eps)==len(done) and {(e["id"],e["seed_index"]):e["score"] for e in eps}==done
        assert all(e["finished"] for e in eps)
        sdk.save_json(OUT/(r["set"]+".public.json"),run)
        for _ in range(24):
            board=c.get("/api/leaderboard",params=dict(set=r["set"],kind="template",scope="core")).raise_for_status().json()
            match=[(i,b) for i,b in enumerate(board,1) if r["run"] in (b.get("runs") or [b["run"]])]
            if len(match)==1 and match[0][1]["n"]==len(done):
                break
            time.sleep(5)
        rank,b=match[0]
        assert b["n"]==len(done) and math.isclose(b["mean"],statistics.mean(done.values()))
        assert b["over"]==sum(e["over_steps"] for e in eps) and b["params"]==r["policy"]["params"]
        sdk.save_json(OUT/(r["set"]+".board.json"),dict(rank=rank,row=b,missing=missing))
        print("verified",r["set"],len(done),r["places"],b["vs_oracle"],"missing",missing,flush=True)

def main():
    scopes=read(HERE/"scope.json")
    assert {k:(len(s["ids"]),s["seeds"]) for k,s in scopes.items()}==dict(hif=(120,8))
    OUT.mkdir(exist_ok=True)
    with (OUT/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mode=sys.argv[1]
        check()
        if mode=="practice":
            import practice
            return practice.main()
        if mode=="smoke":
            prepare(scopes)
            return
        assert mode in ("run","audit","preflight")
        token=sys.stdin.read().strip()
        assert token, "GKBench login missing"
        os.environ["GKBENCH_TOKEN"]=token
        desc=sdk.identity(SPEC)
        with _client(SITE) as c:
            engine=sdk.assert_user(c)
            assert engine["rules_version"]==67
            catalog={x["set"]:x for x in c.get("/api/sets").raise_for_status().json()}
            assert sorted(catalog["hif"]["core"])==scopes["hif"]["ids"] and catalog["hif"]["core_seeds"]==8
            for name,s in scopes.items():
                problems=c.get("/api/sets/"+name+"/problems").raise_for_status().json()
                assert sdk.select(problems,None,None,s["ids"])==s["ids"]
                if catalog[name].get("core"):
                    assert set(s["ids"])==set(catalog[name]["core"]) and s["seeds"]<=catalog[name]["core_seeds"]
            print("account OK; rules",engine["rules_version"],"HIF 120 x 8",flush=True)
            found=lookup(c)
            if mode=="preflight":return
            assert read(OUT/'practice.json')['policy']==desc
            if not (OUT/'hif.json').exists():assert not found
            if mode=="audit":
                records=[read(OUT/(k+".json")) for k in scopes]
            else:
                records=[allocate(c,s,desc,engine) for s in scopes.values()]
                play(c,records)
            audit(c,records)

if __name__=="__main__":
    main()
