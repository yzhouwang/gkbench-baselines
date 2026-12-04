"""Realised allocation per setting (PLAN.md A10; results review pass 1, P2): world-actions a game and the credit left
unused at the game's end (bank_end), on a stage's rows, each (setting, unit) counted once.

    allocation.py ROWS[,MORE] OUT.json [--rr-max N]
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune.stats import read_rows      # noqa: E402


def main():
    rows = read_rows(sys.argv[1].split(","))
    rr_max = int(sys.argv[sys.argv.index("--rr-max") + 1]) if "--rr-max" in sys.argv else 10 ** 9
    seen, by = set(), defaultdict(lambda: dict(n=0, wa=0, bank=0, bank0=0, cpu=0.0))
    for r in rows:
        if r["rr"] >= rr_max or r["key"] in seen:
            continue
        seen.add(r["key"])
        v = by[r["setting"]]
        v["n"] += 1
        v["wa"] += r["world_actions"]
        v["bank"] += r.get("bank_end", 0)
        v["bank0"] += r.get("bank_end", 0) > 0
        v["cpu"] += r["cpu"] + r.get("cache_cpu", 0.0)
    ctl = by["control"]
    out = {s: dict(games=v["n"], world_actions_a_game=v["wa"] / v["n"], bank_end_mean=v["bank"] / v["n"],
                   games_with_credit_left=v["bank0"] / v["n"], cpu_a_game_uncached=v["cpu"] / v["n"],
                   world_actions_vs_control=(v["wa"] / v["n"]) / (ctl["wa"] / ctl["n"]) if ctl["n"] else None)
           for s, v in sorted(by.items())}
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")
    # cpu_a_game_uncached stays in the JSON only: it mixes hosts of different speed (compare settings with T instead)
    print("| setting | world-actions a game (× control) | credit left at the end (mean; share of games) |")
    print("|---|---|---|")
    for s, v in sorted(out.items(), key=lambda kv: kv[1]["world_actions_a_game"]):
        print(f"| {s} | {v['world_actions_a_game']:.0f} ({v['world_actions_vs_control']:.2f}) | "
              f"{v['bank_end_mean']:.1f}; {100 * v['games_with_credit_left']:.0f} % |")


if __name__ == "__main__":
    sys.exit(main())
