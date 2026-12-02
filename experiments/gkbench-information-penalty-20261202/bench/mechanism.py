"""Inspect coincident public histories until the first on/off move difference."""
from collections import Counter
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_bytes())


def winner(meta,key):
    v=meta[key]
    if not meta.get("completed_worlds"):return None
    return meta["root_menu"][int(v[1]>v[0])]


def dist_counter_docs(arm):
    docs=[read(p) for p in (HERE/"receipts/wall"/arm).glob("*/*.json")]
    aggregate=Counter(); samples=[]
    for d in docs:
        for step in d["moves"]:
            m=step["metrics"]
            if "root_menu" not in m:continue
            aggregate["choices"]+=1
            aggregate["worlds"]+=m["completed_worlds"]
            aggregate["maxworlds"]+=m["requested_worlds"]
            aggregate["full"]+=int(m["requested_worlds"]==m["completed_worlds"])
            aggregate["zero_complete"]+=int(not m["completed_worlds"])
            aggregate["native_refusals"]+=bool(m["refusal"])
            aggregate["scored_calls"]+=m["scored_calls"]
            aggregate["expansions"]+=m["expansions"]
            aggregate["rollouts"]+=m["rollouts"]
            aggregate["with_winning_path_events"]+=any(m["winning_path_events"])
            aggregate["winning_path_events"]+=sum(m["winning_path_events"])
            aggregate["corrected_winner_differs_from_raw_on_chosen_paths"]+=winner(m,"objective_sums")!=winner(m,"raw_sums")
            aggregate["nonzero_correction"]+=any(abs(raw-cor)>1e-6 for raw,cor in zip(m["raw_sums"],m["objective_sums"]))
            if not m["enabled"]:
                assert m["raw_sums"]==m["objective_sums"],m
            if m["completed_worlds"]:
                assert winner(m,"objective_sums")==step["action"]
            samples.append(m["completed_worlds"])
    return dict(aggregate)


def main():
    panel=read(HERE/"panel.json")["questions"]
    counts=Counter();divergences=[]
    for q in panel:
        for slot in range(2):
            files=[HERE/"receipts/wall"/arm/q["id"]/f"{slot}.json" for arm in ("on","off")]
            if not all(f.is_file() for f in files):continue
            on,off=map(read,files)
            for i,(ron,roff) in enumerate(zip(on["moves"],off["moves"])):
                m,n=ron["metrics"],roff["metrics"]
                used=ron["action"]!=roff["action"]
                if "root_menu" in m and "root_menu" in n:
                    assert m["root_menu"]==n["root_menu"],(q["id"],i)
                    counts["common_searched"]+=1
                    counts["equal_completed_worlds"]+=m["completed_worlds"]==n["completed_worlds"]
                    counts["common_search_two_full"]+=m["completed_worlds"]==n["completed_worlds"]==m["requested_worlds"]
                    counts["common_with_nonzero_on_correction"]+=any(abs(a-b)>1e-6 for a,b in zip(m["raw_sums"],m["objective_sums"]))
                    if used:
                        a,b=m["completed_worlds"],n["completed_worlds"]
                        kind=("deadline_or_refusal" if a!=b or m["refusal"] or n["refusal"] else
                              "corrected_winner_differs_from_on_raw" if winner(m,"raw_sums")!=ron["action"] else
                              "different_optimized_path_scores")
                        counts["first_diff_"+kind]+=1
                        divergences.append(dict(id=q["id"],slot=slot,family=q["family"],collection=q["collection"],step=i,
                                                cause_description=kind,raw_on=m["raw_sums"],raw_off=n["raw_sums"],
                                                adjusted_on=m["objective_sums"],worlds_on=a,worlds_off=b,
                                                winners_on=m["winning_path_events"],on_score=on["score"],off_score=off["score"]))
                elif used:
                    counts["first_diff_without_both_metadata"]+=1
                if used:break
    out=dict(common_prefix=dict(counts),first_divergence=divergences,on=dist_counter_docs("on"),off=dist_counter_docs("off"),
             scope="On-arm raw sums describe routes selected by its penalized objective; they are not the counterfactual unpenalized optimizer.")
    path=HERE/"mechanism.json";path.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out["common_prefix"],sort_keys=True))


if __name__=="__main__":main()
