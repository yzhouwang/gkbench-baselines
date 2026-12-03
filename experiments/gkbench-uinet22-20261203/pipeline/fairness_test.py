"""Fairness and identity tests of the label pipeline, run before any label (Astra plan review, P0 3 and 4).

    fairness_test.py CONTINUATION_ONNX CONTINUATION_SHA OUT.json

T1  labelling does not touch the true game: FanBudget plays three identity units with labelling on (K = 4, every
    decision) and then off, with the same FanBudget object; moves, final score and final screen must be equal.
T2  the K worlds are the same for every move: two draws of world k at a state give the same pile order, RNG state.
T3  a world does not depend on the hidden state it was drawn from: from the true game G and from a world G' of G
    (same screen, different pile order and RNG), 2,000 worlds each; the top-of-pile card's distribution must agree
    (two-sample chi-square, Wilson-Hilferty z < 3.1, about p > 0.001) and a greedy continuation's mean log score over
    200 worlds each must agree (|t| < 3).
T4  the wrapped 2.1 (ProposerNet on the release file) gives exactly the stock proposer's probabilities on every
    screen of T1.
"""
import json
import math
import os
import random
import sys
from collections import Counter

import common as C
import gen_r


def pile(r):
    """Card numbers of R's draw pile, top first, and the deck RNG state, read from a clone (R is not touched)."""
    s = r.battle.session.clone()
    out = {}
    s.edit(lambda view: out.update(cards=[c["number"] for c in view.deck.deck]))
    return out["cards"], s.deck.rng.state


def first_state(qid, seed, f, min_pile=5):
    r = C.referee(qid, seed)
    while not r.finished:
        legal = r.legal()
        if len(legal) > 1 and len(pile(r)[0]) >= min_pile:
            return r
        f.bank = 0
        action = tuple(legal[0]) if len(legal) == 1 else tuple(f.decide(C.fan_ctx(r, qid, seed)).action)
        r.step(action)
    raise SystemExit(f"no state with a pile of {min_pile} in {qid}")


def main():
    cont_path, cont_sha, out = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])  # the engine changes the cwd
    C.setup_engine()
    f = C.fan(threads=1)
    cont = C.ProposerNet(cont_path, cont_sha, threads=1)
    wrapped21 = C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1)
    units = json.loads((C.REPO / "units/identity.json").read_bytes())["units"]
    picks = [next(u for u in units if u["collection"] == c) for c in ("u-yzhouwang-723768", "nia", "hajime")]
    res = {}

    # T1 + T4
    t1, worst4, screens = [], 0.0, 0
    for u in picks:
        qid, seed, key = u["question"], u["seed"], u["key"]
        seen = []

        def record(r, action, meta):
            seen.append(r.obs())
            if meta is not None:
                gen_r.label_state(r, key, 4, cont)

        f.bank = 0
        on = C.referee(qid, seed)
        moves_on = C.play_fan(on, qid, seed, f, record=record)
        f.bank = 0
        off = C.referee(qid, seed)
        moves_off = C.play_fan(off, qid, seed, f)
        same = moves_on == moves_off and on.score == off.score and on.obs() == off.obs()
        t1.append(dict(unit=key, decisions=len(moves_on), score_on=int(on.score), score_off=int(off.score), same=same))
        for obs in seen:
            if len(obs["legal"]) > 1:
                a, b = f.net.probabilities(obs), wrapped21.probabilities(obs)
                worst4 = max(worst4, max(abs(x - y) for x, y in zip(a, b)))
                screens += 1
    res["T1"] = dict(units=t1, passed=all(x["same"] for x in t1))
    res["T4"] = dict(screens=screens, worst_abs_dp=worst4, passed=worst4 == 0.0)
    print("T1", res["T1"]["passed"], "T4", res["T4"]["passed"], screens, worst4, flush=True)

    # T2
    u = picks[1]
    g = first_state(u["question"], u["seed"], f)
    t2 = []
    for k in range(4):
        a = pile(C.world(g, f"uinet22:w:{u['key']}:{g.decisions}:{k}"))
        b = pile(C.world(g, f"uinet22:w:{u['key']}:{g.decisions}:{k}"))
        t2.append(a == b)
    distinct = len({tuple(pile(C.world(g, f"uinet22:w:{u['key']}:{g.decisions}:{k}"))[0]) for k in range(4)})
    res["T2"] = dict(worlds=4, identical=sum(t2), distinct_piles=distinct, passed=all(t2) and distinct > 1)
    print("T2", res["T2"], flush=True)

    # T3
    alt = C.world(g, "uinet22:test:alternative-hidden-state")
    true_pile, true_rng = pile(g)
    alt_pile, alt_rng = pile(alt)
    if alt.obs() != g.obs() or (alt_pile == true_pile and alt_rng == true_rng):
        raise SystemExit("T3 needs a different hidden state with the same screen")
    tops = {}
    for name, src in (("true", g), ("alt", alt)):
        tops[name] = Counter(pile(C.world(src, f"uinet22:test:t3:{name}:{j}"))[0][0] for j in range(2000))
    cards = sorted(set(tops["true"]) | set(tops["alt"]))
    tv = 0.5 * sum(abs(tops["true"][c] - tops["alt"][c]) / 2000 for c in cards)
    chi = sum((tops["true"][c] - tops["alt"][c]) ** 2 / (tops["true"][c] + tops["alt"][c]) for c in cards)
    df = max(1, len(cards) - 1)
    z_chi = ((chi / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    action = tuple(g.legal()[0])
    means = {}
    for name, src in (("true", g), ("alt", alt)):
        xs = []
        for j in range(200):
            r = C.world(src, f"uinet22:test:t3o:{name}:{j}")
            r.step(action)
            xs.append(math.log(max(1, int(r.score) if r.finished else C.play_greedy(r, cont))))
        m = sum(xs) / len(xs)
        v = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
        means[name] = (m, v)
    t = (means["true"][0] - means["alt"][0]) / math.sqrt((means["true"][1] + means["alt"][1]) / 200 or 1e-12)
    res["T3"] = dict(pile_len=len(true_pile), pile_orders_differ=alt_pile != true_pile, rng_differs=alt_rng != true_rng,
                     top_card_tv=round(tv, 4), chi2=round(chi, 2), df=df, z_chi=round(z_chi, 3), mean_log_score_true=means["true"][0], mean_log_score_alt=means["alt"][0],
                     t=round(t, 3), passed=z_chi < 3.1 and abs(t) < 3)
    print("T3", res["T3"], flush=True)
    res["passed"] = all(res[k]["passed"] for k in ("T1", "T2", "T3", "T4"))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print("DONE fairness_test passed" if res["passed"] else "DONE fairness_test FAILED", flush=True)


if __name__ == "__main__":
    main()
