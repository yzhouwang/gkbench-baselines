"""Independent stock native rules-67 replay, with receipt and operator provenance checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
STOCK=Path(os.environ["GKMS_ROOT"])/"GakumasCLI/native/build/libgkmscore.dylib"
os.environ["GKMSCLIGPU_LIB"]=os.environ["UINET_NATIVE_LIB"]=str(STOCK)


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--arms",nargs="+",required=True,choices=["fan","on","off","matched"])
    opt=ap.parse_args()
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    assert engine.provenance()["rules_version"]==67 and Path(engine.native()[0].lib._name).resolve()==STOCK.resolve()
    questions=read(HERE/"panel.json")["questions"]
    verified=[];failed=[]
    for arm in opt.arms:
        manifest={"fan":"baseline","matched":"matched"}.get(arm,"challenger")
        expected=sha(HERE/(manifest+"-freeze.json"))
        for q in questions:
            cfg=ROOT/"gkbench-p3-full-20261201/questions"/(q["id"]+".json")
            assert sha(cfg)==q["sha256"]
            for slot,seed in enumerate(q["seeds"]):
                rcpt=HERE/"receipts/wall"/arm/q["id"]/(str(slot)+".json")
                err=HERE/"errors"/arm/q["id"]/(str(slot)+".json")
                if not rcpt.exists():
                    e=read(err)
                    assert (e["id"],e["slot"],e["arm"],e["manifest_sha"])==(q["id"],slot,arm,expected)
                    failed.append(dict(arm=arm,qid=q["id"],slot=slot,reason=e["traceback"].strip().splitlines()[-1]))
                    continue
                d=read(rcpt)
                assert (d["id"],d["arm"],d["seed"],d["deal"],d["manifest_sha"])==(q["id"],arm,seed,slot,expected)
                assert d["scope_sha256"]==sha(HERE/"panel.json")
                ref=Referee(read(cfg),seed)
                for step in d["moves"]:
                    m=step["metrics"]
                    if arm!="fan" and len(ref.legal())>1 and not m.get("hard_timeout"):
                        assert m["transitions_per_search"]==(15100 if arm=="matched" else 10000)
                        assert m["enabled"]==(arm=="on")
                    act=tuple(step["action"])
                    assert act in ref.legal(),(arm,q["id"],slot,act)
                    ref.step(act)
                assert d["finished"] and d["replay_verified"] and ref.finished and ref.score==d["score"]
                verified.append(dict(arm=arm,qid=q["id"],slot=slot,score=ref.score,moves=len(d["moves"]),receipt_sha=sha(rcpt)))
    assert len(verified)+len(failed)==len(opt.arms)*20
    out=HERE/("stock-replay"+"-"+"-".join(opt.arms)+".json")
    out.write_text(json.dumps(dict(stock_kernel_sha=sha(STOCK),rules=67,verified=verified,failed=failed),indent=2)+"\n")
    print("replayed",len(verified),sum(r["moves"] for r in verified),"moves; failed",len(failed))


if __name__=="__main__":main()
