"""reuse_audit.py OUT.json FILE...: a score-blind audit of the reuse arms' played games (review pass 1, P1-1).

    env/mac.sh $PWD/frontier/reuse_audit.py $PWD/out/frontier/reuse-audit.json $PWD/out/pilot-reuse/colab/*.jsonl.gz

For every row of a reuse arm it replays the recorded moves through the referee (no search; the final score is only
compared with the row's, never printed) and notes at each decision the turn, the pile's size and the hand. Among the
decisions played from a recorded move ("r") it counts those
  - at a game's first decision: the record was left by the worker's previous game with that setting (play.py resets
    the bank between games, not the plan);
  - whose previous decision was in an earlier turn: the record crossed a turn boundary and its draw;
  - where the pile's size differs from the previous decision's: cards were drawn or returned within the turn.
It also counts the reasons recorded at a game's first decision ("first": no record was held).
"""
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import common as C            # noqa: E402
from fbtune.rows import read_strict       # noqa: E402

ARMS = ("reuse-tuned", "reuse-race3-16x2", "reusesel-tuned", "reuse-race3-8x3", "reuse-race3q-8x3")   # the stack arms too (addendum 4)


def main():
    out = Path(sys.argv[1])
    C.setup_engine()
    seen = set()
    doc = {a: dict(games=0, decisions=0, reused=0, reused_at_first_decision=0, reused_across_a_turn=0,
                   reused_after_pile_change=0, score_mismatch=0, first_decision_reason=Counter(),
                   across_a_turn_by_kind=Counter(), reused_by_kind=Counter(), across_a_turn_forced_between=Counter())
           for a in ARMS}
    cases = []
    for path in sys.argv[2:]:
        for row in read_strict(path):
            a = row["setting"]
            if a not in ARMS or (a, row["unit"]) in seen:
                continue
            seen.add((a, row["unit"]))
            d = doc[a]
            r = C.referee(row["question"], row["seed"])
            at = []                               # (turn, pile, forced moves since the previous decision)
            forced = 0
            for mv in row["moves"]:
                legal = r.legal()
                if len(legal) > 1:
                    s = r.battle.session
                    at.append((int(s.turn), len(s.deck.deck), forced))
                    forced = 0
                else:
                    forced += 1
                r.step(tuple(mv))
            if int(r.score) != row["score"] or len(at) != len(row["dkind"]):
                d["score_mismatch"] += 1
                continue
            d["games"] += 1
            d["decisions"] += len(at)
            d["first_decision_reason"][row["dwhy"][0] or "played"] += 1
            for i, k in enumerate(row["dkind"]):
                if k != "r":
                    continue
                d["reused"] += 1
                d["reused_by_kind"][row["dpk"][i]] += 1
                if i == 0:
                    d["reused_at_first_decision"] += 1
                    cases.append(dict(arm=a, unit=row["unit"], decision=0, what="first decision", kind=row["dpk"][i]))
                    continue
                if at[i][0] != at[i - 1][0]:
                    d["reused_across_a_turn"] += 1
                    d["across_a_turn_by_kind"][row["dpk"][i]] += 1
                    d["across_a_turn_forced_between"][at[i][2]] += 1
                    cases.append(dict(arm=a, unit=row["unit"], decision=i, what="turn", kind=row["dpk"][i],
                                      turns=[at[i - 1][0], at[i][0]], piles=[at[i - 1][1], at[i][1]], forced=at[i][2],
                                      worlds=row["dpn"][i]))
                elif at[i][1] != at[i - 1][1]:
                    d["reused_after_pile_change"] += 1
                    cases.append(dict(arm=a, unit=row["unit"], decision=i, what="pile", kind=row["dpk"][i],
                                      piles=[at[i - 1][1], at[i][1]]))
    for a in ARMS:
        d = doc[a]
        if not d["games"] and not d["score_mismatch"]:
            continue
        print(f"{a}: games {d['games']} (replay mismatches {d['score_mismatch']}), decisions {d['decisions']}, reused {d['reused']} "
              f"({d['reused'] / max(1, d['decisions']):.3f}) by kind {dict(d['reused_by_kind'])}")
        print(f"   reused at a game's first decision {d['reused_at_first_decision']}; reasons at the first decision {dict(d['first_decision_reason'])}")
        print(f"   reused with the previous decision in an earlier turn {d['reused_across_a_turn']} "
              f"({d['reused_across_a_turn'] / max(1, d['reused']):.4f} of reused) by kind {dict(d['across_a_turn_by_kind'])}, "
              f"forced moves between {dict(sorted(d['across_a_turn_forced_between'].items()))}")
        print(f"   reused in the same turn after the pile's size changed {d['reused_after_pile_change']}")
    out.write_text(json.dumps(dict(arms={a: {k: (dict(v) if isinstance(v, Counter) else v) for k, v in d.items()}
                                         for a, d in doc.items()}, cases=cases)) + "\n")


if __name__ == "__main__":
    sys.exit(main())
