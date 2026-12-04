"""The confirmation units (PLAN.md §6), fixed before any tuning game. No tuning game ever plays them.

    make_confirm_units.py

C1 "fbtune:confirm:<question>:<deal>": the 81 evaluation families of uinet22's split (the families of E2, the tuning
    set), 1,024 deals a collection, round-robin over each collection's families and, within a family, over its
    questions (uinet22's make_units.py rule). Same questions as the tuning set; new deals (seeds).
C2 "fbtune:hifcore:<question>:<k>": the 120 HIF core questions (89 families, none in the tuning set), k = 0..7.
    Same questions as the local HIF core round of 12-03 and the hosted HIF core runs; new deals.

Seed of every unit: sha256(key)[:4] & 0x7fffffff (as uinet22). The script refuses a seed or key shared with E2's
7,680 units or uinet22's 960 HIF core units, and records the inputs' sha256.
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
U22 = REPO.parent / "uinet22-20261203"


def int_seed(text):
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big") & 0x7FFFFFFF


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    split_path = U22 / "split/split.json"
    split = json.loads(split_path.read_bytes())
    c1 = []
    per = 1024
    for c, body in split["collections"].items():
        fams = body["eval"]
        for j in range(per):
            fam = fams[j % len(fams)]
            d = j // len(fams)
            qs = fam["questions"]
            qid = qs[d % len(qs)]
            key = f"fbtune:confirm:{qid}:{d}"
            c1.append(dict(key=key, question=qid, collection=c, family=fam["family"], split="confirm", deal=d, rr=j,
                           seed=int_seed(key)))
    c1.sort(key=lambda u: hashlib.sha256(u["key"].encode()).hexdigest())
    for i, u in enumerate(c1):
        u["idx"] = i
    hc_path = U22 / "units/hifcore.json"
    hc = json.loads(hc_path.read_bytes())
    core = sorted({u["question"] for u in hc["units"]})
    fam_of = {u["question"]: u["family"] for u in hc["units"]}
    c2 = []
    for k in range(8):
        for i, q in enumerate(core):
            key = f"fbtune:hifcore:{q}:{k}"
            c2.append(dict(key=key, question=q, collection="hifcore", family=fam_of[q], split="hifcore", deal=k,
                           rr=k * len(core) + i, seed=int_seed(key), idx=len(c2)))
    e2 = json.loads((REPO / "units/e2.json").read_bytes())["units"]
    old_keys = {u["key"] for u in e2} | {u["key"] for u in hc["units"]}
    old_seeds = {(u["question"], u["seed"]) for u in e2} | {(u["question"], u["seed"]) for u in hc["units"]}
    for u in c1 + c2:
        if u["key"] in old_keys or (u["question"], u["seed"]) in old_seeds:
            raise SystemExit(f"unit {u['key']} repeats an E2 or HIF core deal")
    if len({u["key"] for u in c1 + c2}) != len(c1) + len(c2):
        raise SystemExit("duplicate keys")
    e2_fams = {u["family"] for u in e2}
    if {u["family"] for u in c2} & e2_fams:
        raise SystemExit("a HIF core family is in E2")
    if {u["family"] for u in c1} - e2_fams:
        raise SystemExit("C1 has a family outside E2")
    meta = dict(split_sha256=sha(split_path), hifcore_units_sha256=sha(hc_path),
                e2_units_sha256=sha(REPO / "units/e2.json"))
    (REPO / "units/confirm.json").write_text(json.dumps(dict(meta, set="C1", units=c1), indent=0) + "\n")
    (REPO / "units/confirm-hifcore.json").write_text(json.dumps(dict(meta, set="C2", units=c2), indent=0) + "\n")
    by = {}
    for u in c1:
        by[u["collection"]] = by.get(u["collection"], 0) + 1
    print("C1", len(c1), by, "families", len({u["family"] for u in c1}), "questions", len({u["question"] for u in c1}))
    print("C2", len(c2), "questions", len(core), "families", len({u["family"] for u in c2}))
    print(meta)


if __name__ == "__main__":
    sys.exit(main())
