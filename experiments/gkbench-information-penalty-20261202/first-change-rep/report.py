"""Summarize every frozen natural suffix, including identical source games."""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percent(values):
    return float(100 * math.expm1(float(np.mean(values))))


def grouped_interval(x):
    # Match the order, grouping and size of index draws in synthesize.first_changes.
    nc, nf, nd, ns = x.shape
    rng = np.random.default_rng(71231)
    samples = []
    ci = np.arange(nc)[None,:,None,None,None]
    for _ in range(40):
        fi = rng.integers(nf, size=(500,nc,nf,1,1))
        di = rng.integers(nd, size=(500,nc,nf,nd,1))
        si = rng.integers(ns, size=(500,nc,nf,nd,ns))
        samples.extend(x[ci,fi,di,si].mean(axis=(1,2,3,4)))
    return [percent(v) for v in np.quantile(samples,[.025,.975])]


def main():
    panel = HERE.parent / "fanbench/panel.json"
    qs = load(panel)["questions"]
    columns = list(dict.fromkeys(q["collection"] for q in qs))
    audit = load(HERE / "stock-audit.json")
    assert audit["records"] == 60 and audit["panel_sha"] == sha(panel)
    blocks, rows, details = [], [], {}
    arm_metrics = {arm:Counter() for arm in ["on","off"]}
    for collection in columns:
        famvalues = []
        for q in [item for item in qs if item["collection"] == collection]:
            values = []
            for slot, seed in enumerate(q["seeds"]):
                receipt = load(HERE / "receipts" / f"{q['id']}-{slot}" / "-1.json")
                assert receipt["suffix"] == -1
                identical = receipt["identical"]
                if identical:
                    on = off = None
                    log_diff, delta = 0.0, 0
                else:
                    on, off = [receipt["scores"][k] for k in ("on","off")]
                    log_diff, delta = math.log1p(on) - math.log1p(off), on-off
                    for arm, run in receipt["runs"].items():
                        for name in ("cutoffs","overruns","wall","cpu","native_searches"):
                            arm_metrics[arm][name] += run[name]
                values.append(log_diff)
                rows.append(dict(collection=collection, family=q["family"], id=q["id"], slot=slot, seed=seed,
                    identical=identical, prefix=receipt.get("i"), on=on, off=off, delta=delta, log_diff=log_diff))
            famvalues.append(values)
        details[collection] = percent(famvalues)
        blocks.append(famvalues)
    x = np.array(blocks)[...,None]
    assert x.shape == (5,4,3,1)
    changed = [r for r in rows if not r["identical"]]
    summary = dict(pct=percent(x), ci_pct=grouped_interval(x),
        wins=int((x>0).sum()), ties=int((x==0).sum()), losses=int((x<0).sum()),
        structural_zero=len(rows)-len(changed), different_screens=len(changed),
        different_families=len({r["family"] for r in changed}),
        by_collection=details, raw_mean_difference=sum(r["delta"] for r in rows)/len(rows),
        paired_sources=2*len(rows), stock_audit=audit, continuation_metrics=arm_metrics,
        initial_twenty_natural_pct=15.481831677631147,
        diagnostic_selected_after_original_twenty=True,
        receipt_sha={r["id"]+"-"+str(r["slot"]):sha(HERE/"receipts"/f"{r['id']}-{r['slot']}"/"-1.json") for r in rows})
    slot_audit = load(HERE.parent/"semantic-audit.json")
    assert slot_audit["stock_sha"] == audit["kernel_sha"]
    semantics = {(r["id"],r["slot"]):r for r in slot_audit["rows"] if r["study"]=="replication"}
    sensitivity = []
    slot_only = []
    for row in rows:
        meta = semantics[row["id"],row["slot"]]
        assert meta["seed"] == row["seed"] and row["prefix"] == meta.get("first_index")
        duplicate = meta.get("identical_item_different_slot") and meta["next_observation"]=="slot_only"
        row["slot_only"] = bool(duplicate)
        if duplicate:
            assert meta["actions"][0][0] == "drink"
            assert meta["first_distinct_public_action_or_outcome"] > row["prefix"]
            slot_only.append({**row,"actions":meta["actions"],"first_later_event":meta["first_distinct_public_action_or_outcome"]})
        sensitivity.append(0 if duplicate else row["log_diff"])
    masked = np.array(sensitivity).reshape(x.shape)
    assert len(slot_only)==6
    summary["slot_only_sensitivity"] = dict(
        post_hoc=True, n=6, ties=sum(r["on"]==r["off"] for r in slot_only),
        rows=slot_only, all_60_slot_only_zero_pct=percent(masked),
        all_60_slot_only_zero_ci_pct=grouped_interval(masked),
        definition="Same public drink ID, immediate public successor identical up to slots. Set six log differences to zero, preserving family and collection weights.")
    assert sum(len(r["moves"]) for p in (HERE / "receipts").glob("*/-1.json")
               for r in load(p).get("runs", {}).values()) == audit["suffix_moves"]
    (HERE/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    with (HERE/"paired.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print({k:v for k,v in summary.items() if k!='receipt_sha'})


if __name__ == "__main__":
    main()
