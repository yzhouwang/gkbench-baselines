"""Paired public-screen intervention with fixed work and identical bank; no access to the actual deck by either policy."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PANEL_SHA="c34a8e6d2fd459b6035d3b34bde23c3bd1f24169df8aa76a521992c783c8ec4c"
DATA=None

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def init():
    global DATA
    from gkbench import engine
    engine.setup()
    assert engine.provenance()["rules_version"]==67
    sys.path.insert(0,str(ROOT/"gkbench-p3-full-20261201"))
    from npc_runtime import install
    install()
    # A distinct module name also works if the original in-house P3 module named policy is already loaded.
    import importlib.util
    spec=importlib.util.spec_from_file_location("audit_first_conflict",HERE.parent/"policy.py")
    experiment=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=experiment
    spec.loader.exec_module(experiment)
    DATA=dict(a=experiment.BaseFan(threads=2),b=experiment.FirstConflictFan(threads=2))

def run(game):
    from gkbench.referee import Referee
    from gkbench.worlds import export_world,import_world
    path=ROOT/game["path"]
    assert sha(path)==game["sha256"]
    archive=json.loads(path.read_bytes())
    cfg=json.loads((ROOT/"gkbench-p3-full-20261201/questions"/(archive["id"]+".json")).read_bytes())
    ref=Referee(cfg,archive["seed"])
    rows=[]
    for it,old in enumerate(archive["moves"]):
        if it in game["steps"]:
            obs=ref.obs()
            assert len(obs["legal"])>1 and not ref.finished
            seed=f"p4:scrub:{archive['id']}:{archive['seed']}:{it}"
            blob=export_world(ref.sample_world(random.Random(seed)))
            def worlds(count):
                if count!=1:raise ValueError("Expected a single scrubbed state")
                return [import_world(blob)]
            oldm=old["metrics"]
            order=("a","b") if (game['slot']+game['steps'].index(it))%2==0 else ("b","a")
            answer={}
            for arm in order:
                pol=DATA[arm]
                meta=ref.public_meta()
                public_seed=hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest()
                ctx=SimpleNamespace(obs=obs,worlds=worlds,meta=meta,public_meta=meta,loadout=ref.loadout_public,
                                    rng=random.Random(public_seed),budget=0,deadline=None,logical_limit=0,record_incumbent=None)
                pol.bank=int(oldm["initial_credit"])
                start=time.perf_counter();cpu=time.process_time()
                ans=pol.decide(ctx)
                answer[arm]=dict(action=list(ans.action),meta=ans.meta,wall=time.perf_counter()-start,cpu=time.process_time()-cpu)
                assert tuple(ans.action) in ref.legal() and not ans.meta.get("cutoff")
            rows.append(dict(id=archive["id"],slot=archive["deal"],step=it,public_obs_sha=public_seed,
                             bank=oldm["initial_credit"],archive_exact=(answer['a']['action']==old['action'] and [(tuple(a),v) for a,v in answer['a']['meta']['root_values']]==[(tuple(a),v) for a,v in oldm['root_values']]),
                             archive_cutoff=bool(oldm.get('cutoff') or oldm.get('hard_timeout')),**answer))
        if it>=max(game['steps']):break
        ref.step(tuple(old['action']))
    dest=HERE/'rows'/archive["id"]/f"{game['slot']}.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(dest)
    return len(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--workers',type=int,default=2);p.add_argument('--max-games',type=int,default=0)
    args=p.parse_args()
    assert sha(HERE/'sample.json')==PANEL_SHA
    plan=json.loads((HERE/'sample.json').read_bytes())
    target=HERE/'freeze.json'
    srcs=[HERE.parent/'policy.py',HERE/'run.py',HERE/'sample.py',HERE/'sample.json']
    doc={str(p.relative_to(ROOT)):sha(p) for p in srcs}
    if target.exists() and json.loads(target.read_bytes())!=doc:raise ValueError("Audit source changed")
    target.write_text(json.dumps(doc,indent=2)+'\n')
    games=[g for g in plan['deals'] if not (HERE/'rows'/g['id']/f"{g['slot']}.json").exists()]
    if args.max_games:games=games[:args.max_games]
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context('spawn'),initializer=init) as pool:
        futures=[pool.submit(run,g) for g in games]
        for i,f in enumerate(as_completed(futures),1):print(i,len(games),f.result(),flush=True)

if __name__=='__main__':main()
