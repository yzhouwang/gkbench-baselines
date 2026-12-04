"""The common tail panel of amendment 1 (A5): the deals on which the finalists' slowest steps occur.

    tail_panel.py ROWS[,MORE] OUT_UNITS.json --settings A,B,...

For each finalist, its 6 deals with the largest single-decision CPU in its tuning games (per decision: dvcpu, the
process CPU plus the stored CPU of cached calls; for ranking only), skipping deals of the timing sample T (rr < 13,
already timed) and taking the next one instead; ties by unit key. A factorial cell with no tuning rows yet (A15: the
panel runs at the start of S2) takes the union of its levels' deals, chosen the same way from the levels' rows. The union is written as a units file (E2's unit
records), which every finalist and the control then play on the Mac at 2 threads with no cache (env/tail_mac.sh).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune.stats import read_rows      # noqa: E402

PER = 6
T_RR = 13


def main():
    rows = read_rows(sys.argv[1].split(","))
    out = Path(sys.argv[2])
    settings = sys.argv[sys.argv.index("--settings") + 1].split(",")
    units = {u["key"]: u for u in json.loads((Path(__file__).resolve().parents[1] / "units/e2.json").read_bytes())["units"]}
    peak = {}
    for r in rows:
        if r["setting"] in settings and r["rr"] >= T_RR and r["dvcpu"]:
            k = (r["setting"], r["unit"])
            peak[k] = max(peak.get(k, 0.0), max(r["dvcpu"]))
    chosen, by_setting = set(), {}
    for s in settings:
        ranked = sorted(((v, u) for (ss, u), v in peak.items() if ss == s), key=lambda x: (-x[0], x[1]))[:PER]
        by_setting[s] = [dict(unit=u, peak_dvcpu=round(v, 3)) for v, u in ranked]
        chosen |= {u for _v, u in ranked}
    for s in settings:              # A15: a factorial cell with no rows yet takes its levels' deals (the union)
        if "+" in s and not by_setting[s]:
            by_setting[s] = [d for lv in s.split("+") for d in by_setting.get(lv) or [
                dict(unit=u, peak_dvcpu=round(v, 3)) for v, u in sorted(
                    ((v, u) for (ss, u), v in peak.items() if ss == lv), key=lambda x: (-x[0], x[1]))[:PER]]]
            chosen |= {d["unit"] for d in by_setting[s]}
    doc = dict(rule=__doc__.strip().splitlines()[0], per_setting=by_setting,
               units=[units[u] for u in sorted(chosen, key=lambda k: units[k]["idx"])])
    out.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"tail panel: {len(doc['units'])} deals for {len(settings)} finalists -> {out}")


if __name__ == "__main__":
    sys.exit(main())
