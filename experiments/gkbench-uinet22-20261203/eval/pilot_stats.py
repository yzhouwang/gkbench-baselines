"""The size pilot's statistics and readings (PILOT.md §6), read once after G, H and F end.

    pilot_stats.py G.jsonl.gz H.jsonl.gz F.jsonl.gz CHOOSE.json LAT_S.json LAT_M.json OUT.json

G, H: merged pipeline/play_greedy_d.py rows (E2's units rr < 512; the HIF core units rr < 480). F: merged
pipeline/play_eval.py rows with the pick as candidate (fan22 / greedy22 = the pick). Ledgers: out/e2-final/e2.jsonl.gz
and out/hifcore-final/hc.jsonl.gz. Checks first (any failure stops before a statistic): 2.1 alone in G equals E2's
ledger on every deal, in H the HIF core ledger's; FanBudget(2.1) and 2.1 alone in F equal E2's ledger; the pick alone
in F equals the pick in G.

Statistics: eval/stats.py's hierarchical paired bootstrap (collection-equal, family-equal; 20,000 replicates, seed
20261203) on x = log max(1, B) - log max(1, A); on H also deal-equal (deal bootstrap, same seed), as HIFCORE.md.
  P1 size: G, M against S, x = mean over the two seeds of log M - mean over the two seeds of log S. "M is worth it for a
     standalone player" if point >= +2 % and lower > 0; "no size gain at this label count" if upper < +2 %;
     otherwise inconclusive. Diagnostics: each seed's M vs S, and seed 2 against seed 1 within each size.
  P2 learning curve: validation agreement (CHOOSE.json) by size and fraction. Gap = M - S at f25, f50 and f100 (the
     mean of the two seeds); seed spread = |seed 1 - seed 2| at f100, the larger of the two sizes. "More labels favour
     M" if gap(f100) - gap(f25) > that spread; otherwise "they do not".
  P3 standalone: the pick (CHOOSE.json, by validation agreement) against 2.1 alone on G and H; every full-data arm
     against 2.1 alone and against 2.2 alone on G. Captured share: mean x(pick vs 2.1 alone) / mean x(FanBudget(2.1) vs
     2.1 alone) on the same deals (G family-equal points; H deal-equal points).
  P4 proposer: F, FanBudget(pick) against FanBudget(2.1), family-equal, with FanBudget's CPU ratio; "proposer upgrade"
     if point >= +1 % and lower > 0.
  P5 latency: median ms of S and M (each against 2.1 in its own latency.py run) and their ratios to 2.1.
"""
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats as S  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FULL = ["S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21"]


def load(path):
    return {r["key"]: r for r in S.load(path)}


def geo(*xs):
    return math.exp(sum(math.log(max(1, x)) for x in xs) / len(xs))


def fam_eq(rows, a, b):
    return S.summarise(S.tree(rows, a, b))


def deal_eq(rows, a, b):
    x = np.asarray([math.log(max(1, r[b])) - math.log(max(1, r[a])) for r in rows])
    rng = np.random.default_rng(S.SEED)
    boot = np.asarray([x[rng.integers(len(x), size=len(x))].mean() for _ in range(S.REPS)])
    return dict(point=S.pct(x.mean()), lo=S.pct(np.quantile(boot, 0.025)), hi=S.pct(np.quantile(boot, 0.975)),
                mean_log=float(x.mean()), deals=len(x))


def mean_log_fam(rows, a, b):
    t = S.tree(rows, a, b)
    return float(np.mean([S.point(f) for f in t.values()]))


def main():
    g_path, h_path, f_path, choose_path, lat_s, lat_m, out = sys.argv[1:8]
    G, H, F = load(g_path), load(h_path), load(f_path)
    e2 = load(REPO / "out/e2-final/e2.jsonl.gz")
    hc = load(REPO / "out/hifcore-final/hc.jsonl.gz")
    ch = json.loads(Path(choose_path).read_bytes())
    pick = ch["pick"]
    bad = [k for k, r in G.items() if r["scores"]["greedy21"] != e2[k]["greedy21"]]
    bad += [k for k, r in H.items() if r["scores"]["greedy21"] != hc[k]["greedy21"]]
    bad += [k for k, r in F.items() if (r["fan21"], r["greedy21"]) != (e2[k]["fan21"], e2[k]["greedy21"])]
    bad += [k for k, r in F.items() if k in G and r["greedy22"] != G[k]["scores"][pick]]
    if bad:
        raise SystemExit(f"replay checks failed on {len(bad)} deals: {bad[:5]}")
    missing_f = [k for k in F if k not in G]
    g = []
    for k, r in sorted(G.items()):
        row = dict(key=k, collection=r["collection"], family=r["family"], **r["scores"],
                   fan21=e2[k]["fan21"], greedy22=e2[k]["greedy22"])
        row["S_avg"] = geo(row["S0-f100"], row["S0-f100-s2"])
        row["M_avg"] = geo(row["M0-f100"], row["M0-f100-s2"])
        g.append(row)
    h = [dict(key=k, collection="hif", family=r["family"], **r["scores"], fan21=hc[k]["fan21"]) for k, r in sorted(H.items())]
    f = [dict(key=k, collection=r["collection"], family=r["family"], fan21=r["fan21"], fan_pick=r["fan22"],
              cpu21=r["cpu_fan21"], cpu_pick=r["cpu_fan22"]) for k, r in sorted(F.items())]
    res = dict(deals=dict(G=len(g), H=len(h), F=len(f), F_outside_G=len(missing_f)), pick=pick,
               checks="2.1 alone (G, H, F), FanBudget(2.1) (F) and the pick alone (F vs G) equal their ledgers")

    # P1
    p1 = fam_eq(g, "S_avg", "M_avg")
    if p1["point"] >= 2.0 and p1["lo"] > 0:
        r1 = "M is worth it for a standalone player"
    elif p1["hi"] < 2.0:
        r1 = "no size gain at this label count"
    else:
        r1 = "inconclusive"
    res["P1_size"] = dict(M_vs_S_seed_mean=p1, reading=r1,
                          seed1=fam_eq(g, "S0-f100", "M0-f100"), seed2=fam_eq(g, "S0-f100-s2", "M0-f100-s2"),
                          S_seed2_vs_seed1=fam_eq(g, "S0-f100", "S0-f100-s2"),
                          M_seed2_vs_seed1=fam_eq(g, "M0-f100", "M0-f100-s2"))
    # P2
    ag = {k: v["agreement"] for k, v in ch["arms"].items()}
    gap = {"f25": ag["M0-f25"] - ag["S0-f25"], "f50": ag["M0-f50"] - ag["S0-f50"],
           "f100": (ag["M0-f100"] + ag["M0-f100-s2"]) / 2 - (ag["S0-f100"] + ag["S0-f100-s2"]) / 2}
    spread = max(abs(ag["S0-f100"] - ag["S0-f100-s2"]), abs(ag["M0-f100"] - ag["M0-f100-s2"]))
    res["P2_learning_curve"] = dict(
        agreement={k: round(v, 4) for k, v in ag.items()},
        chosen_epoch={k: v["chosen_epoch"] for k, v in ch["arms"].items()},
        refs={k: round(v["agreement"], 4) for k, v in ch["refs"].items()},
        gap_M_minus_S={k: round(v, 4) for k, v in gap.items()}, seed_spread_f100=round(spread, 4),
        reading="more labels favour M" if gap["f100"] - gap["f25"] > spread else "more labels do not favour M")
    # P3
    fan_g = mean_log_fam(g, "greedy21", "fan21")
    pick_g = mean_log_fam(g, "greedy21", pick)
    hp, hf = deal_eq(h, "greedy21", pick), deal_eq(h, "greedy21", "fan21")
    res["P3_standalone"] = dict(
        G_pick_vs_21=fam_eq(g, "greedy21", pick), H_pick_vs_21_deal_equal=hp,
        H_pick_vs_21_family_equal=fam_eq(h, "greedy21", pick),
        G_fan21_vs_21=fam_eq(g, "greedy21", "fan21"), H_fan21_vs_21_deal_equal=hf,
        captured_share=dict(G=round(pick_g / fan_g, 4), H=round(hp["mean_log"] / hf["mean_log"], 4)),
        G_arms_vs_21={a: fam_eq(g, "greedy21", a) for a in FULL},
        G_arms_vs_22={a: fam_eq(g, "greedy22", a) for a in FULL},
        H_arms_vs_21_deal_equal={a: deal_eq(h, "greedy21", a) for a in FULL})
    # P4
    p4 = fam_eq(f, "fan21", "fan_pick")
    res["P4_proposer"] = dict(fan_pick_vs_fan21=p4, cpu_ratio=round(sum(r["cpu_pick"] for r in f) / sum(r["cpu21"] for r in f), 4),
                              reading="proposer upgrade" if p4["point"] >= 1.0 and p4["lo"] > 0 else "no proposer upgrade")
    # P5
    ls, lm = json.loads(Path(lat_s).read_bytes()), json.loads(Path(lat_m).read_bytes())
    res["P5_latency"] = dict(S=ls, M=lm)
    Path(out).write_text(json.dumps(res, indent=1) + "\n")
    short = {k: res[k] for k in ("deals", "pick")}
    short.update(P1=dict(res["P1_size"]["M_vs_S_seed_mean"], reading=r1), P2=res["P2_learning_curve"]["reading"],
                 P3=dict(G=res["P3_standalone"]["G_pick_vs_21"], H=hp, captured=res["P3_standalone"]["captured_share"]),
                 P4=dict(p4, cpu=res["P4_proposer"]["cpu_ratio"]))
    print(json.dumps(short, indent=1))


if __name__ == "__main__":
    main()
