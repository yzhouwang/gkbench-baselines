"""Family-level influence for the frozen primary comparison."""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
def main():
    rows=list(csv.DictReader((HERE/"scores.csv").open()))
    effects=defaultdict(list)
    for r in rows:
        if not r.get("on_score") or not r.get("off_score"):continue
        a,b=float(r["on_score"]),float(r["off_score"])
        if min(a,b)>0:
            effects[r["family"]].append(math.log(a/b))
    if len(effects)<2:return
    mean=lambda x:sum(x)/len(x)
    means={f:mean(v) for f,v in effects.items()}
    table=[]
    for r in rows[::2]:
        fam=r["family"]
        if fam not in means:continue
        table.append(dict(family=fam,id=r["id"],collection=r["collection"],plan=r["plan"],positive_pairs=len(effects[fam]),
                          gain_pct=100*math.expm1(means[fam]),
                          all_but_this_family_pct=100*math.expm1(mean([v for f,v in means.items() if f!=fam]))))
    (HERE/"family-influence.json").write_text(json.dumps(table,indent=2)+"\n")


if __name__=="__main__":main()
