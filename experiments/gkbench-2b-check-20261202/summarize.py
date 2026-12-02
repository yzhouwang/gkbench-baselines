"""Aggregate game scores on identical deals, including zeros, with per-question sensitivity."""
import csv
import json
import math
from pathlib import Path
from statistics import mean

D=Path(__file__).resolve().parent
G=D/"fullgames"
MODELS=["v3","cont3","v6a"]
NAMES={"v3":"ckpt-v3-2b","cont3":"ckpt-cont3-v1-2b","v6a":"ckpt-v6a-2b"}
def read(p):return json.loads(p.read_bytes())


def compare(rows,a,b,offset=0):
    groups={}
    for r in rows:
        x,y=r[a]+offset,r[b]+offset
        if x>0 and y>0:
            groups.setdefault(r["collection"],[]).append(math.log(x/y))
    if not groups:return None
    return 100*math.expm1(mean([mean(v) for v in groups.values()]))


def main():
    rows=[]
    for case in read(G/"selection.json")["alltypes"]:
        q=case["q"]
        out=dict(case)
        for k in ["fan","greedy"]:
            if k=="fan":file=D.parent/"gkbench-context-draw-20261202/bench/receipts/wall/fan"/q/"0.json"
            else:file=D.parent/"gkbench-context-draw-20261202/greedy/receipts"/q/"0.json"
            r=read(file); assert r["seed"]==case["seed"];out[k]=r["score"]
        for k,m in NAMES.items():
            file=G/("alltypes-"+m)/(q+"-0.json")
            r=read(file) if file.exists() else {}
            if r.get("finished"):
                assert r["health"]["model"]==m and r["seed"]==case["seed"]
                out[k]=r["score"]
        rows.append(out)
    summary={}
    for a,b in [("v3","fan"),("cont3","fan"),("v6a","fan"),("greedy","fan"),("v3","greedy"),("v6a","greedy"),("cont3","greedy"),("v6a","v3"),("v6a","cont3"),("cont3","v3")]:
        common=[r for r in rows if a in r and b in r]
        if not common:continue
        positive=sum(min(r[a],r[b])>0 for r in common)
        w=sum(r[a]>r[b] for r in common);l=sum(r[a]<r[b] for r in common)
        summary[f"{a}/{b}"]=dict(n=len(common),positive=positive,ratio=compare(common,a,b),log1p=compare(common,a,b,1),wtl=[w,len(common)-w-l,l])
    (D/"paired-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    with (D/"paired-scores.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])[:5]+["fan","greedy"]+MODELS)
        writer.writeheader();writer.writerows(rows)
    print({k:(v["n"],round(v["ratio"],2) if v["ratio"] is not None else None) for k,v in summary.items()})
if __name__=="__main__":main()
