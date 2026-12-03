"""Family split for UINet 2.2: training, validation and evaluation families, fixed before any label or score.

Families: the studies' rule (gkbench-p4-20261201/reveal/bench/prepare.py `families`: same idol, base-card multiset
IoU >= 85 %). Exam questions only (no lessons).

Excluded from training (never labelled):
  - the 36 families of the headroom and fair-judge panels (gkbench-six-20261201 confirm/ and bench/panel.json);
  - the families of the 120 HIF core questions (the board's list, hosted/hif-core.json);
  - the validation and evaluation families below.
Evaluation families: per collection, drawn by a fixed hash order from families outside the two lists above,
preferring families no earlier panel used ("unseen"). Validation families: the same way, for checkpoint choice only.
"""
import hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path

WS = Path("<workspace>")
sys.path.insert(0, str(WS / "gkbench-p4-20261201/reveal/bench"))
from prepare import CATALOG, COLLECTIONS, families, old_panels, read  # noqa: E402

ROOT = "uinet22-split-2026-12-03"
EVAL_SHARE, VAL_SHARE = 0.30, 0.10


def h(x):
    return hashlib.sha256(f"{ROOT}:{x}".encode()).hexdigest()


def panel_ids(path):
    body = read(path)
    out = []
    for tab in [body.get("questions", [])] + list(body.get("split", {}).values()):
        if isinstance(tab, list):
            out += [r["id"] for r in tab if isinstance(r, dict) and "id" in r]
    return out


def main():
    catalog = [q for q in read(CATALOG / "plan.json")["questions"] if q["kind"] != "lesson"]
    fam = families(catalog)
    coll = {q["id"]: q["collection"] for q in catalog}
    used = set(old_panels())
    panels = []
    for p in sorted(WS.glob("gkbench-*-2026120[123]/**/panel.json")) + sorted(WS.glob("gkbench-*-2026120[123]/**/manifest.json")):
        if "gkbench-submission-" in str(p):
            continue
        try:
            ids = [q for q in panel_ids(p) if q in fam]
        except Exception:
            continue
        if ids:
            panels.append(str(p.relative_to(WS)))
            used.update(ids)
    seen = {fam[q] for q in used if q in fam}
    analysis = {fam[q] for p in ("gkbench-six-20261201/confirm/panel.json", "gkbench-six-20261201/bench/panel.json")
                for q in panel_ids(WS / p)}
    core = {fam[q] for q in json.loads((WS / "gkbench-six-20261201/hosted/hif-core.json").read_bytes()) if q in fam}
    members = defaultdict(list)
    for q in catalog:
        members[fam[q["id"]]].append(q["id"])
    out = dict(root=ROOT, rule=__doc__, panels_counted=panels, collections={})
    for c in COLLECTIONS:
        fs = sorted({fam[q["id"]] for q in catalog if q["collection"] == c})
        free = [f for f in fs if f not in analysis and f not in core]
        unseen = sorted([f for f in free if f not in seen], key=h)
        seen_free = sorted([f for f in free if f in seen], key=h)
        order = unseen + seen_free            # unseen families go to evaluation first
        n_eval = max(2, round(EVAL_SHARE * len(free)))
        n_val = max(1, round(VAL_SHARE * len(free)))
        ev, va, tr = order[:n_eval], order[n_eval:n_eval + n_val], order[n_eval + n_val:]
        out["collections"][c] = dict(
            families=len(fs), analysis_panel=sorted(f for f in fs if f in analysis), hif_core=sorted(f for f in fs if f in core),
            unseen_free=len(unseen),
            eval=[dict(family=f, unseen=f not in seen, questions=sorted(q for q in members[f] if coll[q] == c)) for f in ev],
            val=[dict(family=f, unseen=f not in seen, questions=sorted(q for q in members[f] if coll[q] == c)) for f in va],
            train=[dict(family=f, unseen=f not in seen, questions=sorted(q for q in members[f] if coll[q] == c)) for f in tr])
        print(c, "families", len(fs), "analysis", len(out["collections"][c]["analysis_panel"]), "core", len(out["collections"][c]["hif_core"]),
              "free", len(free), "unseen free", len(unseen), "-> eval", len(ev), "(unseen %d)" % sum(f not in seen for f in ev),
              "val", len(va), "train", len(tr), "(train questions %d)" % sum(len(x["questions"]) for x in out["collections"][c]["train"]))
    Path(__file__).with_name("split.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
