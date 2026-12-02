"""Summarize the frozen, paired intervention. An absent receipt can never count as a tie."""
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PAIRS = (("B", "C"), ("B", "A"), ("C", "A"))
SPLITS = {"natural": [-1], "conditional": list(range(8))}
ARMS = ("A","B","C")


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pct(log_ratio):
    return float(100 * np.expm1(log_ratio))


def bootstrap(values):
    # values axes are collection / family / natural opening / evaluator suffix.
    c, f, s, e = values.shape
    rng = np.random.default_rng(781203)
    ci = np.arange(c)[None, :, None, None, None]
    means = []
    for _ in range(40):
        fi = rng.integers(f, size=(500,c,f,1,1))
        si = rng.integers(s, size=(500,c,f,s,1))
        if e == 1:
            sample = values[ci,fi,si,0]
        else:
            ei = rng.integers(e, size=(500,c,f,s,e))
            sample = values[ci,fi,si,ei]
        means.extend(sample.mean(axis=(1,2,3,4)))
    return [pct(v) for v in np.quantile(means,[.025,.975])]


def quantiles(rows):
    return {k:float(v) for k,v in zip(("p50","p95","max"), np.quantile(rows,[.5,.95,1]))}


def main():
    panel = read(HERE/"panel.json")
    questions = panel["questions"]
    cols = list(dict.fromkeys(q["collection"] for q in questions))
    assert len(cols)==5 and len({q["family"] for q in questions})==20
    qids = {c:[q["id"] for q in questions if q["collection"]==c] for c in cols}
    assert all(len(ids)==4 for ids in qids.values())
    manifest = file_sha(HERE/"freeze.json")
    cases, decisions, terminals, detail = {}, {}, {}, []
    receipt_totals = Counter()
    for q in questions:
        for slot,seed in enumerate(q["seeds"]):
            key = f"{q['id']}-{slot}"
            cp,dp = (HERE/d/f"{key}.json" for d in ("cases","decisions"))
            case,decision = read(cp),read(dp)
            assert (case["seed"],case["family"],case["sha256"])==(seed,q["family"],q["sha256"])
            assert decision["case_sha"]==file_sha(cp) and decision["manifest_sha"]==manifest
            cases[key],decisions[key]=case,decision
            ac=decision["actions"]
            materialized=len({tuple(a) for a in ac.values()})>1
            for split,idxs in SPLITS.items():
                for index in idxs:
                    row = dict(key=key,family=q["family"],collection=q["collection"],plan=q["plan"],specialty=q["specialty"],
                               seed=seed,status=decision["status"],split=split,suffix=index,structural_tie=int(not materialized))
                    for a in ARMS:
                        row["action_"+a] = json.dumps(ac[a],separators=(",",":")) if ac else ""
                        row["score_"+a] = ""
                    path=HERE/"terminals"/key/f"{index}.json"
                    if materialized:
                        t = read(path)
                        assert (t["decision_sha"],t["manifest_sha"],t["key"],t["deck_index"])==(file_sha(dp),manifest,key,index)
                        scores=t["scores"]
                        assert all(scores[a]>=0 for a in ARMS)
                        for a in ARMS: row["score_"+a]=scores[a]
                        receipt_totals[split+"_cells"]+=1
                        receipt_totals["paths"]+=len(t["traces"])
                        for tr in t["traces"]:
                            receipt_totals["moves"]+=len(tr["moves"])
                            receipt_totals["tail_soft_cutoffs"]+=tr["cutoffs"]
                            receipt_totals["tail_hard_overruns"]+=tr["overruns"]
                    else:
                        assert not path.exists()
                    for a,b in PAIRS:
                        row[a+b]=float(np.log1p(scores[a])-np.log1p(scores[b])) if materialized else 0.
                    terminals[key,index]=row
                    detail.append(row)
    dc = [d for d in decisions.values() if d["status"]=="decision"]
    decstats = dict(Counter(d["status"] for d in decisions.values()))
    decstats.update(visible_reveals=sum(d["reveal"] for d in dc), new_visible_vs_root=sum(d["new_visible_vs_root"] for d in dc),
                    matched=sum(d["hint"] is not None for d in dc), hint_outside_top_two=sum(d["metrics"]["B"]["menu_changed"] for d in dc),
                    any_distinct=sum(len({tuple(a) for a in d["actions"].values()})>1 for d in dc),
                    distinct_bc=sum(d["actions"]["B"]!=d["actions"]["C"] for d in dc),
                    distinct_ba=sum(d["actions"]["B"]!=d["actions"]["A"] for d in dc),
                    distinct_ca=sum(d["actions"]["C"]!=d["actions"]["A"] for d in dc),
                    flagged=sum(d["order_audit"]["flagged"] for d in dc),
                    constrained=sum(d["order_audit"]["constrained"] for d in dc),
                    inserted=sum(d["order_audit"]["live_nonreshuffle_insertions"]>0 for d in dc),
                    prefix_soft_cutoffs=sum(c["prefix_soft"] for c in cases.values()))
    arm_stats={}
    for host in ["all","mac","lan"]:
        rows=[d for d in dc if host=="all" or cases[d["key"]]["host"]==host]
        prep=sum(d["prep"]["cpu"] for d in rows)
        hint_use=sum(x["metrics"]["cpu"] for d in rows for x in d["hint_history"])
        stats={"screens":len(rows),"prep_cpu":prep,"hint_lookup_cpu":hint_use,
               "unequal_blocks":sum(d["metrics"]["B"]["completed_blocks"]!=d["metrics"]["C"]["completed_blocks"] for d in rows),
               "same_menu_unequal_action":sum(not d["metrics"]["B"]["menu_changed"] and d["actions"]["B"]!=d["actions"]["C"] for d in rows)}
        for arm in ARMS:
            m=[d["metrics"][arm] for d in rows]
            stats[arm]={"cpu":sum(x["cpu"] for x in m),"wall":quantiles([x["wall"] for x in m]),
                        "full":sum(x.get("full_comparison",0) for x in m),"blocks":sum(x.get("completed_blocks",0) for x in m),
                        "overruns":sum(x.get("hard_overrun",0) for x in m)}
        stats["bc_cpu_pct"]=100*(stats["B"]["cpu"]/stats["C"]["cpu"]-1)
        stats["bc_cpu_including_hint_pct"]=100*((stats["B"]["cpu"]+prep+hint_use)/stats["C"]["cpu"]-1)
        arm_stats[host]=stats
    comparisons={}
    for split,idxs in SPLITS.items():
        for a,b in PAIRS:
            pair=a+b
            x=np.array([[[[terminals[f"{qid}-{s}",i][pair] for i in idxs] for s in range(4)] for qid in qids[c]] for c in cols])
            wtl=[int((x>0).sum()),int((x==0).sum()),int((x<0).sum())]
            disputed=[d for d in dc if d["actions"][a]!=d["actions"][b]]
            vals=[terminals[d["key"],i][pair] for d in disputed for i in idxs]
            positives=[]; zero_pairs=0
            for d in disputed:
                for i in idxs:
                    r=terminals[d["key"],i]; va,vb = r["score_"+a],r["score_"+b]
                    if va>0 and vb>0: positives.append(np.log(va/vb))
                    else: zero_pairs+=1
            info=dict(pct=pct(x.mean()),interval=bootstrap(x),wtl=wtl,
                      changed_screens=len(disputed),changed_families=len({d["family"] for d in disputed}),
                      changed_pct=pct(np.mean(vals)) if vals else None,
                      positive_disputed_site_pct=pct(np.mean(positives)) if positives else None,
                      disputed_zero_pairs=zero_pairs,
                      by_collection={c:pct(x[i].mean()) for i,c in enumerate(cols)})
            extras={}
            for name,keep in [
                ("outside_top_two_hint",lambda d:d["metrics"]["B"]["menu_changed"]),
                ("with_reveal",lambda d:d["reveal"]),
                ("no_active_insertion",lambda d:not d["order_audit"]["live_nonreshuffle_insertions"] and not d["order_audit"]["constrained"] and not d["order_audit"]["flagged"]),
                ("active_insertion_or_constraint",lambda d:bool(d["order_audit"]["live_nonreshuffle_insertions"] or d["order_audit"]["constrained"] or d["order_audit"]["flagged"])),
                ("matched_blocks",lambda d:d["metrics"]["B"]["completed_blocks"]==d["metrics"]["C"]["completed_blocks"])]:
                subset=[d for d in dc if keep(d)]
                ds=[terminals[d["key"],i][pair] for d in subset for i in idxs]
                extras[name]=dict(screens=len(subset),changed_screens=sum(d["actions"][a]!=d["actions"][b] for d in subset),
                                  pct=pct(np.mean(ds)) if ds else None,wtl=[sum(v>0 for v in ds),sum(v==0 for v in ds),sum(v<0 for v in ds)])
            info["diagnostics"]=extras
            comparisons[split+"_"+pair]=info
    report=dict(manifest=manifest,collections=cols,plans=dict(Counter(q["plan"] for q in questions)),
                specialties=dict(Counter(q["specialty"] for q in questions)),prespecified_openings=len(cases),
                actions=decstats,terminal_receipts=dict(receipt_totals),comparisons=comparisons,timing=arm_stats)
    (HERE/"summary.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    with (HERE/"paired.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=detail[0].keys());writer.writeheader();writer.writerows(detail)
    print(json.dumps({k:(round(r["pct"],3),r["interval"]) for k,r in comparisons.items()},ensure_ascii=False))
    print(decstats)


if __name__=="__main__":main()
