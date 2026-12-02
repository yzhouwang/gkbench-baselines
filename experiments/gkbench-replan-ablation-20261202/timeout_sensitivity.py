"""Serial repeat of the three tail cells with wall-clock overruns."""
import json
import math
import os
from pathlib import Path
import socket
import sys

import referee_trial as trial
from prefixes import HERE, read, write
from run import manifest, sha


CELLS = [("AS-283S67SS-1", 4), ("AS-283S67SS-3", 1), ("AS-283S67SS-2", 1)]


def rerun():
    frozen = manifest()
    for key, i in CELLS:
        cp = HERE / "cases" / f"{key}.json"
        dp = HERE / "decisions" / f"{key}.json"
        d = read(dp)
        assert d["case_sha"] == sha(cp) and d["manifest_sha"] == frozen
        row = trial.evaluate(read(cp), d, i, threads=2, seconds=10)
        path = HERE / "timeout-check" / key / f"{i}.json"
        write(path, dict(**row, host=socket.gethostname(), decision_sha=sha(dp), manifest_sha=frozen))
        print("Completed", key, i, flush=True)


def report():
    # Select the stock binary before native or SDK imports.
    stock = Path(os.environ["GKMS_ROOT"]) / "GakumasCLI/native/build/libgkmscore.dylib"
    os.environ["GKMSCLIGPU_LIB"] = os.environ["UINET_NATIVE_LIB"] = str(stock)
    from verify import check_terminal
    import numpy as np
    sys.path.insert(0, str(HERE))
    from report import bootstrap
    assert trial.setup() == stock.resolve()
    frozen = manifest()
    panel = read(HERE / "panel.json")
    per_family = {c: [] for c in dict.fromkeys(q["collection"] for q in panel["questions"])}
    for q in panel["questions"]:
        per_family[q["collection"]].append(q["family"])
    family_slot = {f: (i, j) for i, families in enumerate(per_family.values()) for j, f in enumerate(families)}
    conditional = np.zeros((5, 4, 4, panel["conditional_deals"]))
    terms = []
    panel_sum = dict(primary=0., sensitivity=0.)
    cases = list((HERE / "cases").glob("*.json"))
    families = {}
    for cp in cases:
        c = read(cp)
        families[c["family"]] = 1 + families.get(c["family"], 0)
    for cp in cases:
        c = read(cp)
        key = c["key"]
        dp = HERE / "decisions" / f"{key}.json"
        for i in range(panel["conditional_deals"]):
            path = HERE / "terminals" / key / f"{i}.json"
            if not path.exists():
                assert len({tuple(a) for a in read(dp)["actions"].values()}) < 2
                continue
            old = new = read(path)
            if (key, i) in CELLS:
                new = read(HERE / "timeout-check" / key / f"{i}.json")
                verified = check_terminal(c, read(dp), new, sha(dp), frozen, i)
                assert new["deck_hash"] == old["deck_hash"]
                terms.append(dict(key=key, deck_index=i, verification=verified,
                                  previous=old["scores"], repeated=new["scores"],
                                  same_moves=[a["moves"] == b["moves"] for a, b in zip(old["traces"], new["traces"])],
                                  old_overruns=sum(a["overruns"] for a in old["traces"]),
                                  new_overruns=sum(a["overruns"] for a in new["traces"])))
            for name, row in [("primary", old), ("sensitivity", new)]:
                scores = row["scores"]
                diff = math.log1p(scores["B"]) - math.log1p(scores["C"])
                panel_sum[name] += diff / (len(families) * families[c["family"]] * panel["conditional_deals"])
                if name == "sensitivity":
                    conditional[(*family_slot[c["family"]], c["slot"], i)] = diff
    assert len(terms) == len(CELLS)
    summary = dict(cells=terms, conditional_BC_pct={k: 100*math.expm1(v) for k,v in panel_sum.items()},
                   sensitivity_conditional_BC_interval95=bootstrap(conditional),
                   stock_sha256=sha(stock), manifest_sha256=frozen)
    write(HERE / "timeout-check/stock-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    {"rerun": rerun, "report": report}[sys.argv[1]]()
