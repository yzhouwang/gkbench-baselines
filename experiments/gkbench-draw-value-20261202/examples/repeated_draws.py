"""Repeat the exact same public decision on fresh randomness, varying a fixed pair of cards."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LABELS = HERE.parent / "labels"
sys.path.insert(0, str(LABELS))
import generate as source
from gkbench.referee import Referee

PAIRS_PER_SCREEN = 64


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def select():
    """Use only public metadata, the identities at the swap, and the held-out family split."""
    questions = source.read(LABELS / "manifest.json")["questions"]
    choices = {}
    for q in questions:
        if q["split"] != "dev":
            continue
        game = source.read(LABELS / "games" / q["family"] / "0.json")
        for row, evidence in zip(game["rows"], game["evidence"], strict=True):
            a, b = row["card_a"], row["card_b"]
            if a["id"] == b["id"] or row["limit"] - row["turn"] < 2:
                continue
            key = hashlib.sha256(("fixed-screen-draw-example-v1/" + row["screen"]).encode()).hexdigest()
            if q["plan"] in choices and choices[q["plan"]][0] <= key:
                continue
            choices[q["plan"]] = key, {
                "id": q["id"], "family": q["family"], "plan": q["plan"],
                "seed": game["seed"], "decision": row["decision"], "action": row["action"],
                "public_hash": row["public_hash"], "turn": row["turn"], "turn_limit": row["limit"],
                "k": row["k"], "pool": sorted(evidence["pre_order"]),
                "a_slot": evidence["pre_order"][row["inside"]], "a_card": a,
                "b_slot": evidence["pre_order"][row["outside"]], "b_card": b,
            }
    assert set(choices) == {"PLAN1", "PLAN2", "PLAN3"}
    cases = [record for _, record in sorted(choices.values(), key=lambda pair: pair[1]["plan"])]
    path = HERE / "cases.json"
    if path.exists():
        assert source.read(path) == cases
    else:
        write(path, cases)
    return cases


def set_rng(battle, rng):
    session = battle.session
    saved = session._export()
    state = type(saved).from_buffer_copy(bytes(saved))
    state.rng = rng
    session._lib.gk_import(session._core, C.byref(state), C.byref(session._round.md), C.byref(session._round.rd))
    session._dirty()


def finish(battle):
    moves = []
    while not battle.finished:
        _, action = source.policy(battle)
        battle.step(action)
        moves.append(action)
    return int(battle.score), moves


def evaluate(case):
    source.init()
    game = source.read(LABELS / "games" / case["family"] / "0.json")
    before = Referee(source.config(case["id"]), case["seed"]).battle
    for move in game["moves_a"][:case["decision"]]:
        before.step(tuple(move))
    obs, action = source.policy(before)
    assert source.digest(source.enc(obs)) == case["public_hash"] and list(action) == case["action"]
    pairs = []
    for i in range(24000):
        seed = int.from_bytes(hashlib.sha256(f"fixed-screen-draw-suffix-v1/{case['id']}/{i}".encode()).digest()[:4], "big") or 1
        natural = before.clone()
        set_rng(natural, seed)
        mirror = natural.clone()
        assert natural.obs() == before.obs() == mirror.obs()
        original = source.instrument(natural, action)
        positions = list(original.before[:original.n])
        if sorted(positions) != case["pool"] or original.k != case["k"]:
            continue
        a_pos, b_pos = (positions.index(case[name]) for name in ("a_slot", "b_slot"))
        strings = natural.session._round.strings
        if any((strings[original.id[pos]], original.up[pos]) != (case[key]["id"], case[key]["u"])
               for pos, key in ((a_pos, "a_card"), (b_pos, "b_card"))):
            continue
        a_visible, b_visible = a_pos < original.k, b_pos < original.k
        if a_visible == b_visible:
            continue
        draw_position, rest_position = (a_pos, b_pos) if a_visible else (b_pos, a_pos)
        swap = source.instrument(mirror, action, (draw_position, rest_position))
        assert swap.n == original.n and swap.k == original.k and swap.rng_after == original.rng_after
        expected = positions.copy()
        expected[a_pos], expected[b_pos] = expected[b_pos], expected[a_pos]
        assert list(swap.before[:swap.n]) == positions and list(swap.after[:swap.n]) == expected
        arm_a, arm_b = (natural, mirror) if a_visible else (mirror, natural)
        digests = [hashlib.sha256(bytes(arm.session._export())).hexdigest() for arm in (arm_a, arm_b)]
        score_a, moves_a = finish(arm_a)
        score_b, moves_b = finish(arm_b)
        pairs.append(dict(rng=seed, a=score_a, b=score_b, moves_a=moves_a, moves_b=moves_b,
                          inside=draw_position, outside=rest_position, a_natural=a_visible,
                          post_a=digests[0], post_b=digests[1]))
        if len(pairs) == PAIRS_PER_SCREEN:
            break
    assert len(pairs) == PAIRS_PER_SCREEN
    delta = np.array([r["a"] - r["b"] for r in pairs])
    rng = np.random.default_rng(7824012)
    boot = rng.choice(delta, size=(20000, len(delta)), replace=True).mean(axis=1)
    return dict(case=case, screened=i+1, paired=len(pairs), scale=source.scale(obs),
                mean_delta=float(delta.mean()), mean_a=float(np.mean([r["a"] for r in pairs])),
                mean_b=float(np.mean([r["b"] for r in pairs])), ci=np.quantile(boot, [.025,.975]).tolist(),
                wins=int((delta>0).sum()), ties=int((delta==0).sum()), losses=int((delta<0).sum()), rows=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seal-only", action="store_true")
    args = parser.parse_args()
    cases = select()
    if not args.seal_only:
        results = []
        for case in cases:
            results.append(evaluate(case))
            print(case["plan"], case["id"], results[-1]["paired"], flush=True)
        write(HERE / "paired.json", results)
