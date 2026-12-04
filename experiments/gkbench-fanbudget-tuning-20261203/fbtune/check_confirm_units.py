"""Read-only checks of the confirmation units (amendment 1, review P2): (question, seed) unique across C1 and C2 and
against E2 and uinet22's HIF core units (31-bit seeds can collide where keys do not); keys unique; C1's question roster
equals the questions of the 81 evaluation families of uinet22's split; the files' sha256 as registered in PLAN.md.

    check_confirm_units.py
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
U22 = REPO.parent / "uinet22-20261203"
REGISTERED = {"units/confirm.json": "bacd56b3", "units/confirm-hifcore.json": "21f2b2bc", "units/e2.json": "614fac66"}


def main():
    bad = []
    for rel, pre in REGISTERED.items():
        if not hashlib.sha256((REPO / rel).read_bytes()).hexdigest().startswith(pre):
            bad.append(f"{rel} sha256 differs from the registered {pre}")
    c1 = json.loads((REPO / "units/confirm.json").read_bytes())["units"]
    c2 = json.loads((REPO / "units/confirm-hifcore.json").read_bytes())["units"]
    e2 = json.loads((REPO / "units/e2.json").read_bytes())["units"]
    hc = json.loads((U22 / "units/hifcore.json").read_bytes())["units"]
    new = c1 + c2
    if len({u["key"] for u in new}) != len(new):
        bad.append("duplicate keys in C1+C2")
    qs = [(u["question"], u["seed"]) for u in new]
    if len(set(qs)) != len(qs):
        bad.append(f"{len(qs) - len(set(qs))} repeated (question, seed) pairs in C1+C2")
    old = {(u["question"], u["seed"]) for u in e2 + hc}
    if set(qs) & old:
        bad.append(f"{len(set(qs) & old)} (question, seed) pairs repeat E2 or the HIF core round")
    split = json.loads((U22 / "split/split.json").read_bytes())
    roster = {q for body in split["collections"].values() for f in body["eval"] for q in f["questions"]}
    if {u["question"] for u in c1} != roster:
        bad.append("C1's questions differ from the evaluation families' roster")
    if {u["question"] for u in c1} != {u["question"] for u in e2}:
        bad.append("C1's questions differ from E2's")
    print(f"C1 {len(c1)} C2 {len(c2)}; distinct (question, seed) {len(set(qs))}; roster {len(roster)} questions; "
          f"checks {'all passed' if not bad else 'FAILED'}")
    for b in bad:
        print("  ", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
