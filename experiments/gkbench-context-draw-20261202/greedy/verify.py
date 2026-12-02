"""Recompute the public policy and each terminal under the original referee binary."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

from run import HERE, ROOT, SETUP, read, sha


def main():
    stock=Path(os.environ["GKMS_ROOT"])/"GakumasCLI/native/build/libgkmscore.dylib"
    os.environ["GKMSCLIGPU_LIB"]=os.environ["UINET_NATIVE_LIB"]=str(stock)
    from gkbench import engine
    from gkbench.referee import Referee
    from npc_runtime import install
    from ghl_uinet_prior import PublicPolicy
    engine.setup()
    install()
    assert engine.provenance()["rules_version"] == 67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    net=PublicPolicy(threads=1)
    manifest=read(HERE/"freeze.json")
    assert manifest["model_sha"]==sha(Path(os.environ["GKMS_UINET_MODEL"])) and manifest["panel_sha"]==sha(SETUP)
    seal=sha(HERE/"freeze.json")
    verified=[]
    for q in read(SETUP)["questions"]:
        config=ROOT/"gkbench-p3-full-20261201/questions"/f"{q['id']}.json"
        assert sha(config)==q["sha256"]
        for slot,seed in enumerate(q["seeds"]):
            path=HERE/"receipts"/q["id"]/f"{slot}.json"
            d=read(path)
            assert (d["seed"],d["slot"],d["id"],d["freeze_sha"])==(seed,slot,q["id"],seal)
            ref=Referee(read(config),seed)
            for move in d["moves"]:
                obs=ref.obs()
                legal=list(map(tuple,obs["legal"]))
                action=tuple(move["action"])
                assert action in ref.legal() and len(legal)==move["legal"] and move["cpu_s"]>=0
                probs=net.probabilities(obs)
                assert legal[probs.index(max(probs))]==action
                ref.step(action)
            assert ref.finished and ref.score==d["score"] and abs(sum(m["cpu_s"] for m in d["moves"])-d["decision_cpu_s"])<1e-10
            verified.append(dict(id=q["id"],family=q["family"],slot=slot,seed=seed,score=d["score"],receipt_sha=sha(path),
                                 moves=ref.decisions,free_moves=sum(m["legal"]>1 for m in d["moves"])))
    audit=dict(rules=67,engine=sha(stock),model_sha=manifest["model_sha"],panel_sha=manifest["panel_sha"],
               independently_rechecked_greedy_actions=sum(x["moves"] for x in verified),verified=verified)
    (HERE/"verified.json").write_text(json.dumps(audit,indent=2)+"\n")
    print(len(verified),audit["independently_rechecked_greedy_actions"])


if __name__=="__main__":
    main()
