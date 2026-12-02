"""Replay G3a under the unmodified judge and independently recompute original public ONNX decisions."""
import os
from pathlib import Path
from g3a import HERE,ROOT,sha,EXPECTED,agent
from run_greedy import read,write,PANEL


def main():
    stock=Path(os.environ["GKMS_ROOT"])/"GakumasCLI/native/build/libgkmscore.dylib"
    os.environ["GKMSCLIGPU_LIB"]=os.environ["UINET_NATIVE_LIB"]=str(stock)
    from gkbench import engine
    from gkbench.referee import Referee
    net=agent()
    assert Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    ledger=[]
    for q in read(PANEL)["questions"]:
        config=ROOT/"gkbench-p3-full-20261201/questions"/f"{q['id']}.json"
        for slot,seed in enumerate(q["seeds"]):
            path=HERE/"greedy"/q["id"]/f"{slot}.json"
            r=read(path)
            assert (r["id"],r["slot"],r["seed"],r["run"],r["policy"],r["panel"],r["model"])==(q["id"],slot,seed,
                 sha(HERE/"run_greedy.py"),sha(HERE/"g3a.py"),sha(PANEL),EXPECTED)
            net.reset()
            ref=Referee(read(config),seed)
            for move in r["moves"]:
                obs=ref.obs()
                legal=obs["legal"]
                assert len(legal)==move["legal"]
                action=net.native.decide(obs)["action"] if len(legal)>1 else legal[0]
                assert action==move["action"] and tuple(action) in ref.legal()
                ref.step(tuple(action))
            assert ref.finished and ref.score==r["score"] and ref.decisions==len(r["moves"])
            ledger.append(dict(id=r["id"],slot=slot,seed=seed,score=ref.score,moves=ref.decisions,sha=sha(path)))
    write(HERE/"greedy-verified.json",dict(stock_sha=sha(stock),panel_sha=sha(PANEL),rules=67,policy=EXPECTED,
                                          actions=sum(x["moves"] for x in ledger),verified=ledger))
    print(len(ledger),sum(x["moves"] for x in ledger))

if __name__=="__main__":main()
