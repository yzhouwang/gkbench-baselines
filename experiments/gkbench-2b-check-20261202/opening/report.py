"""Estimate the value of the model's first choice from identical public continuations."""
from collections import Counter
from pathlib import Path
import json
import numpy as np

HERE=Path(__file__).resolve().parent
GAMES=HERE.parent/"fullgames"
def read(p):return json.loads(p.read_bytes())


def run():
    all_cases=read(GAMES/"selection.json")["alltypes"]
    output={}
    for model in ["ckpt-v3-2b","ckpt-v6a-2b","ckpt-cont3-v1-2b"]:
        rows=[]
        counts=Counter()
        for item in all_cases:
            q=item["q"]
            prices=read(HERE/"rows"/(q+".json"))
            receipt=read(GAMES/("alltypes-"+model)/(q+"-0.json"))
            assert receipt["finished"] and prices["seed"]==receipt["seed"]
            i=prices["index"]
            first=receipt["moves"][i]
            legal=prices["legal"]
            model_action=first["action"]
            model_index=legal.index(model_action)
            old=legal.index(prices["uinet"])
            assert str(model_index+1)==first["choice"]
            probs=first["probabilities"]
            assert set(probs)=={str(j+1) for j in range(len(legal))}
            ordered=sorted(range(len(legal)),key=lambda i:(i!=model_index,-probs[str(i+1)],i))
            counts["changed"]+=old!=model_index
            counts["UINet_first_in_2B_top2"]+=old in ordered[:2]
            values=np.array(prices["scores"])
            natural=values[[model_index,old],0].tolist()
            fresh=values[[model_index,old],1:].tolist()
            rows.append(dict(q=q,collection=item['collection'],old=old,new=model_index,natural=natural,fresh=fresh))
        def aggregate(domain):
            per=[(np.log1p(np.asarray(r[domain])[0])-np.log1p(np.asarray(r[domain])[1])).mean() for r in rows]
            return round(100*np.expm1(np.mean(per)),3)
        output[model]=dict(n=len(rows),counts=counts,natural_log1p_pct=aggregate("natural"),fresh_log1p_pct=aggregate("fresh"),rows=rows)
    (HERE/"summary.json").write_text(json.dumps(output,indent=2)+"\n")
if __name__=="__main__":run()
