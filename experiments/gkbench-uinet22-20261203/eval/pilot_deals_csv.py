"""Per-deal CSVs of the size pilot, for a reviewer to recompute PILOT_REPORT.md without the binary ledgers, and a
manifest that ties them to their inputs and to the code that read them (sha256 of each).

    python3 eval/pilot_deals_csv.py OUTDIR

Reads out/pilot-final/{g,h,f}.jsonl.gz, out/e2-final/e2.jsonl.gz, out/hifcore-final/hc.jsonl.gz and the pilot's JSON
records; writes OUTDIR/pilot-g-deals.csv, pilot-h-deals.csv, pilot-f-deals.csv and pilot-deals-manifest.json. Columns
are the ones eval/pilot_stats.py uses (scores are final game scores; cpu in CPU-seconds). Computes no statistic.
"""
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIN = REPO / "out/pilot-final"
ARMS = ["greedy21", "S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    with gzip.open(p, "rt") as fh:
        return {r["key"]: r for r in map(json.loads, fh)}


def write(path, header, rows):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    return sha(path)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    G, H, F = load(FIN / "g.jsonl.gz"), load(FIN / "h.jsonl.gz"), load(FIN / "f.jsonl.gz")
    e2 = load(REPO / "out/e2-final/e2.jsonl.gz")
    hc = load(REPO / "out/hifcore-final/hc.jsonl.gz")
    meta = ["key", "collection", "family", "rr"]
    done = {}
    done["pilot-g-deals.csv"] = write(
        out / "pilot-g-deals.csv", meta + ARMS + ["fan21_ledger", "greedy22_ledger", "greedy21_ledger"],
        [[k, r["collection"], r["family"], r["rr"]] + [r["scores"][a] for a in ARMS]
         + [e2[k]["fan21"], e2[k]["greedy22"], e2[k]["greedy21"]] for k, r in sorted(G.items())])
    done["pilot-h-deals.csv"] = write(
        out / "pilot-h-deals.csv", meta + ARMS + ["fan21_ledger", "greedy22_ledger", "greedy21_ledger"],
        [[k, r["collection"], r["family"], r["rr"]] + [r["scores"][a] for a in ARMS]
         + [hc[k]["fan21"], hc[k]["greedy22"], hc[k]["greedy21"]] for k, r in sorted(H.items())])
    done["pilot-f-deals.csv"] = write(
        out / "pilot-f-deals.csv",
        meta + ["fan21", "fan_pick", "greedy21", "greedy_pick", "cpu_fan21", "cpu_fan_pick", "first_diff",
                "fan21_ledger", "greedy21_ledger"],
        [[k, r["collection"], r["family"], r["rr"], r["fan21"], r["fan22"], r["greedy21"], r["greedy22"],
          r["cpu_fan21"], r["cpu_fan22"], "" if r["first_diff"] is None else r["first_diff"],
          e2[k]["fan21"], e2[k]["greedy21"]] for k, r in sorted(F.items())])
    man = dict(
        csv=done,
        inputs={p: sha(REPO / p) for p in [
            "out/pilot-final/g.jsonl.gz", "out/pilot-final/h.jsonl.gz", "out/pilot-final/f.jsonl.gz",
            "out/pilot-final/choose.json", "out/pilot-final/latency-S.json", "out/pilot-final/latency-M.json",
            "out/pilot-final/stats.json", "out/e2-final/e2.jsonl.gz", "out/hifcore-final/hc.jsonl.gz"]},
        code={p: sha(REPO / p) for p in ["eval/pilot_stats.py", "eval/stats.py", "eval/pilot_deals_csv.py"]},
        note="pilot g/h/f merged by pipeline/merge_e2.py (see out/pilot-final/*-merge.json); the pick is S21")
    (out / "pilot-deals-manifest.json").write_text(json.dumps(man, indent=1) + "\n")
    print(json.dumps(man["csv"], indent=1))


if __name__ == "__main__":
    main()
