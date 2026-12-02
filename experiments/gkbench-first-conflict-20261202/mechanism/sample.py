"""Freeze a phase-balanced audit of non-forced decisions on prior FanBudget trajectories."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HISTORY = ROOT / "gkbench-six-20261201"
DOMAIN = "first-conflict-mechanism-20261202-v1"

def digest(x):
    return hashlib.sha256(x).hexdigest()

def main():
    samples = []
    deals = []
    for tag, folder in (("primary", "bench"), ("confirm", "confirm")):
        panel = json.loads((HISTORY/folder/"panel.json").read_bytes())
        for q in panel["questions"]:
            for slot in (0, 1):
                path = HISTORY/"headroom/receipts"/tag/"wall/A-fan_budget"/q["id"]/f"{slot}.json"
                rec = json.loads(path.read_bytes())
                assert rec["finished"] and rec["replay_verified"] and rec["seed"] == q["seeds"][slot]
                moves = [i for i,m in enumerate(rec["moves"]) if m["metrics"].get("legal_count",0)>1]
                assert len(moves)>=3
                chosen=[]
                for k in range(3):
                    bucket = moves[len(moves)*k//3 : len(moves)*(k+1)//3]
                    i = min(bucket,key=lambda t:digest(f"{DOMAIN}/{q['id']}/{slot}/{t}".encode()))
                    chosen.append(i)
                    samples.append(dict(id=q["id"],slot=slot,step=i,third=k,specialty=q["specialty"],family=q["family"]))
                deals.append(dict(id=q["id"],slot=slot,path=str(path.relative_to(ROOT)),sha256=digest(path.read_bytes()),steps=chosen))
    doc = dict(description="One prehashed eligible decision per early/middle/late third of each of 72 archived baseline games. No action, score, native-call count or conflict statistic enters selection. Evaluate both arms on identical scrubbed input and predecision bank, with fixed work and no time cutoff.",deals=deals,states=samples)
    out = HERE/"sample.json"
    if out.exists() and json.loads(out.read_bytes())!=doc:raise RuntimeError("Study selection changed")
    out.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n")
    print("states",len(samples),"families",len({s["family"] for s in samples}),"selection",digest(out.read_bytes()))
if __name__=="__main__":
    main()
