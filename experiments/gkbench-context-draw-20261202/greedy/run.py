"""Direct publicly observed UINet 2.1 policy, with no search or hidden-state access."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SETUP=HERE.parent/"bench/panel.json"
sys.path[:0]=[str(ROOT/"gkbench-baselines-release/algorithms"),str(ROOT/"gkbench-p3-full-20261201")]

def read(path): return json.loads(path.read_bytes())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def network():
    from gkbench import engine
    from ghl_uinet_prior import PublicPolicy
    from npc_runtime import install
    engine.setup()
    install()
    assert engine.provenance()["rules_version"]==67
    begin=time.process_time()
    model=PublicPolicy(threads=1)
    return model,time.process_time()-begin


def make_choice(policy,obs):
    legal=obs["legal"]
    if len(legal)==1:
        return tuple(legal[0])
    probabilities=policy.probabilities(obs)
    return tuple(legal[max(range(len(legal)),key=probabilities.__getitem__)])


def play(q,slot,seal):
    from gkbench.referee import Referee
    out=HERE/"receipts"/q["id"]/f"{slot}.json"
    if out.exists():
        existing=read(out)
        assert existing["freeze_sha"]==seal and existing["seed"]==q["seeds"][slot]
        return
    model,initialization=network()
    config=ROOT/"gkbench-p3-full-20261201/questions"/f"{q['id']}.json"
    assert sha(config)==q["sha256"]
    ref=Referee(read(config),q["seeds"][slot])
    legal_moves=[]
    while not ref.finished:
        t=time.process_time_ns()
        w=time.perf_counter_ns()
        obs=ref.obs()
        action=make_choice(model,obs)
        cpu=(time.process_time_ns()-t)*1e-9
        wall=(time.perf_counter_ns()-w)*1e-9
        legal_moves.append(dict(action=action,legal=len(obs["legal"]),cpu_s=cpu,wall_s=wall))
        ref.step(action)
    receipt=dict(id=q["id"],family=q["family"],slot=slot,seed=q["seeds"][slot],score=ref.score,
                 moves=legal_moves,freeze_sha=seal,decision_cpu_s=sum(x["cpu_s"] for x in legal_moves),
                 shared_worker_init_cpu_s=initialization,worker_pid=os.getpid(),host=platform.node())
    out.parent.mkdir(exist_ok=True,parents=True)
    temp=out.with_suffix(".tmp")
    temp.write_text(json.dumps(receipt,separators=(",",":"))+"\n")
    temp.replace(out)


def main():
    frozen=dict(panel_sha=sha(SETUP),policy_sha=sha(ROOT/"gkbench-baselines-release/algorithms/ghl_uinet_prior.py"),
                model_sha=sha(Path(os.environ["GKMS_UINET_MODEL"])),native=sha(Path(os.environ["GKMSCLIGPU_LIB"])),
                run_sha=sha(Path(__file__)),threads=1)
    f=HERE/"freeze.json"
    if f.exists():
        assert read(f)==frozen
    else:
        f.write_text(json.dumps(frozen,indent=2)+"\n")
    seal=sha(f)
    with ProcessPoolExecutor(2,mp_context=multiprocessing.get_context("spawn")) as pool:
        futures=[pool.submit(play,q,s,seal) for q in read(SETUP)["questions"] for s in range(len(q["seeds"]))]
        for n,future in enumerate(as_completed(futures),1):
            future.result()
            if n%25==0: print(n,flush=True)
    print("complete",len(futures))


if __name__=="__main__":
    main()
