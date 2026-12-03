"""Held-out label metrics of proposers on R-labelled states.

    recall.py LABELS.jsonl.gz[,...] OUT.json NAME=ONNX[=SHA] ...

Per decision (more than one legal move): m[a] = mean over worlds of q[a]; the R-best is argmax m (ties: every move
at the maximum counts as best). For each model: top-two by probability (ties by the legal tuple, as FanBudget's
propose), recall2 / recall3 = some best move in its top two / three, top1 = its first move is a best move, regret1 = (max m - m[first])
/ max m, regret2 = (max m - max over its top two of m) / max m. Rows keep collection and family for cluster
bootstraps; FanBudget's own move ("a" in the label) is scored as model "fan".
"""
import json, sys
from pathlib import Path
import common as C


def main():
    paths = sys.argv[1].split(",")
    out = sys.argv[2]
    nets = {}
    for spec in sys.argv[3:]:
        name, m, *s = spec.split("=")
        nets[name] = C.ProposerNet(m, s[0] if s else None, threads=1)
    rows, skipped = [], 0
    for path in paths:
        for ep in C.read_jsonl_gz(path):
            for d in ep["decisions"]:
                obs, q = d["obs"], d["q"]
                legal = [tuple(a) for a in obs["legal"]]
                m = [sum(v) / len(v) for v in q]
                top = max(m)
                if len(legal) < 2:
                    continue
                if top <= 0:
                    skipped += 1
                    continue
                best = {i for i, x in enumerate(m) if x == top}
                row = dict(collection=ep["collection"], family=ep["family"], key=ep["key"], i=d["i"], n=len(legal),
                           kind_best=sorted({legal[i][0] for i in best}))
                picks = {"fan": [d["a"]]}
                for name, net in nets.items():
                    p = net.probabilities(obs)
                    picks[name] = sorted(range(len(legal)), key=lambda i: (-p[i], legal[i]))[:3]
                for name, pk in picks.items():
                    row[name] = dict(top1=int(pk[0] in best), recall2=int(any(i in best for i in pk[:2])) if len(pk) > 1 else None,
                                     recall3=int(any(i in best for i in pk[:3])) if len(pk) > 1 else None,
                                     regret1=(top - m[pk[0]]) / top, regret2=(top - max(m[i] for i in pk[:2])) / top,
                                     kind1=legal[pk[0]][0])
                rows.append(row)
    Path(out).write_text(json.dumps(dict(labels=paths, models={k: str(v.model) for k, v in nets.items()},
                                         skipped_nonpositive=skipped, rows=rows)) + "\n")
    for name in ["fan"] + list(nets):
        r = [x[name] for x in rows]
        print(name, "decisions", len(r), "top1", round(sum(x["top1"] for x in r) / len(r), 4),
              "recall2", round(sum(x["recall2"] or 0 for x in r) / len(r), 4) if name != "fan" else "-",
              "regret1", round(sum(x["regret1"] for x in r) / len(r), 5))


if __name__ == "__main__":
    main()
