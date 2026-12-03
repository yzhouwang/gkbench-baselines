"""Units for a local round on GKBench's HIF core questions (practice deals; nothing is sent to the site).

    make_hifcore_units.py CORE.json OUT.json [DEALS]

CORE.json is the board's HIF core list (120 question IDs, as frozen for the 12-02 hosted runs). Each question gets
DEALS practice deals (default 8, the site's core_seeds), keyed "uinet22:hifcore:<question>:<k>"; the seed is
sha256(key)[:4] & 0x7fffffff, never a site deal. rr = k * 120 + the question's index, so rr < 120 * n is every
question's first n deals (a balanced prefix). Family: the question's family in split/split.json's HIF families; every
core family must equal the split's hif_core list and in no train, val or eval list (2.2 never saw them).
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PREPARE = REPO.parent / "gkbench-p4-20261201/reveal/bench"


def int_seed(text):
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big") & 0x7FFFFFFF


def main():
    core_path, out = sys.argv[1], sys.argv[2]
    deals = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    core = sorted(json.loads(Path(core_path).read_bytes()))
    if len(core) != 120 or len(set(core)) != 120:
        raise SystemExit("expected 120 distinct core questions")
    split_bytes = (REPO / "split/split.json").read_bytes()
    hif = json.loads(split_bytes)["collections"]["hif"]
    sys.path.insert(0, str(PREPARE))
    from prepare import CATALOG, families, read      # the split's own family rule (split/make_split.py)
    catalog = [q for q in read(CATALOG / "plan.json")["questions"] if q["kind"] != "lesson"]
    fam_of = families(catalog)
    missing = [q for q in core if q not in fam_of]
    if missing:
        raise SystemExit(f"core questions without a family: {missing[:5]} ({len(missing)})")
    fams = sorted({fam_of[q] for q in core})
    used = {f["family"] for k in ("train", "val", "eval") for f in hif[k]}
    if set(fams) != set(hif["hif_core"]) or set(fams) & used:
        raise SystemExit(f"core families differ from the split's hif_core ({len(fams)} vs {len(hif['hif_core'])}) "
                         f"or overlap train/val/eval: {sorted(set(fams) & used)}")
    units = []
    for k in range(deals):
        for i, q in enumerate(core):
            key = f"uinet22:hifcore:{q}:{k}"
            units.append(dict(key=key, question=q, collection="hif", family=fam_of[q], split="hifcore", deal=k,
                              rr=k * len(core) + i, seed=int_seed(key), idx=len(units)))
    doc = dict(units=units, core_sha256=hashlib.sha256(Path(core_path).read_bytes()).hexdigest(),
               split_sha256=hashlib.sha256(split_bytes).hexdigest(), questions=len(core), families=len(fams),
               deals_per_question=deals)
    Path(out).write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps({k: v for k, v in doc.items() if k != "units"}))


if __name__ == "__main__":
    main()
