"""Replay every independent replication receipt on the unmodified rules-67 evaluator."""
import hashlib,json,os
from pathlib import Path

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
STOCK=Path(os.environ["GKMS_ROOT"])/"GakumasCLI/native/build/libgkmscore.dylib"
os.environ["GKMSCLIGPU_LIB"]=os.environ["UINET_NATIVE_LIB"]=str(STOCK)


def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    assert engine.provenance()["rules_version"]==67 and Path(engine.native()[0].lib._name).resolve()==STOCK.resolve()
    panel=HERE.parent/"fanbench/panel.json";qs=read(panel)["questions"];rows=[];failures=[]
    for arm in ("fan","off","on"):
        origin=HERE/(("fan" if arm=="fan" else "paired")+"-freeze.json")
        digest=sha(origin)
        for q in qs:
            config=ROOT/"gkbench-p3-full-20261201/questions"/(q["id"]+".json")
            assert sha(config)==q["sha256"]
            for slot,seed in enumerate(q["seeds"]):
                cp=HERE/"receipts/wall"/arm/q["id"]/f"{slot}.json"
                if not cp.exists():
                    e=read(HERE/"errors"/arm/q["id"]/f"{slot}.json")
                    assert (e["arm"],e["id"],e["slot"],e["manifest_sha"])==(arm,q["id"],slot,digest)
                    failures.append(dict(arm=arm,id=q["id"],slot=slot,error=e["traceback"].strip().splitlines()[-1]))
                    continue
                d=read(cp)
                assert (d["id"],d["seed"],d["arm"],d["deal"],d["manifest_sha"],d["scope_sha256"])==(q["id"],seed,arm,slot,digest,sha(panel))
                assert d["threads"]==2 and d["finished"] and d["replay_verified"]
                ref=Referee(read(config),seed)
                for move in d["moves"]:
                    candidates=ref.legal();a=tuple(move["action"]);m=move["metrics"]
                    assert a in candidates
                    if arm!="fan" and len(candidates)>1 and not m.get("hard_timeout"):
                        assert m["enabled"]==(arm=="on") and m["transitions_per_search"]==10000 and m["requested_worlds"]==16
                    ref.step(a)
                assert ref.finished and ref.score==d["score"]
                rows.append(dict(arm=arm,id=q["id"],slot=slot,seed=seed,score=ref.score,moves=len(d["moves"]),receipt_sha=sha(cp)))
    assert len(rows)+len(failures)==180
    out=dict(stock=sha(STOCK),panel=sha(panel),verified=rows,failed=failures)
    (HERE/"stock-replay.json").write_text(json.dumps(out,indent=2)+"\n")
    print(len(rows),"games,",sum(r["moves"] for r in rows),"moves,",len(failures),"failures")

if __name__=="__main__":main()
