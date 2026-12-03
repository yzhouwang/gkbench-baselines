"""Units (question, fresh deal) for a split of split/split.json.

    make_units.py SPLIT_NAME DEALS OUT.json --domain DOMAIN
DEALS is either one number (that many deals per family) or per-collection unit counts, "hajime=600,nia=550,...":
a collection's units go round-robin over its families (family order as in split.json), and within a family
round-robin over its questions. Units are written in the order of sha256(key), so any prefix of the file mixes
the collections. Seeds come from the unit key "uinet22:<domain>:<question>:<deal>", fixed before any game. Each unit
keeps "rr", its round-robin index within the collection: the units with rr < n are the same whichever larger count
was asked for, so a prefix by rr is a balanced smaller set. The file records the split's sha256.
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def int_seed(text):
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big") & 0x7FFFFFFF


def main():
    name, deals, out = sys.argv[1], sys.argv[2], sys.argv[3]
    if "--domain" not in sys.argv:
        raise SystemExit("--domain is required")
    domain = sys.argv[sys.argv.index("--domain") + 1]
    split_bytes = (REPO / "split/split.json").read_bytes()
    split = json.loads(split_bytes)
    counts = None
    if "=" in deals:
        counts = {k: int(v) for k, v in (x.split("=") for x in deals.split(","))}
        if set(counts) != set(split["collections"]):
            raise SystemExit(f"counts must name every collection: {sorted(split['collections'])}")
    units = []
    for c, body in split["collections"].items():
        fams = body[name]
        n = counts[c] if counts else int(deals) * len(fams)
        for j in range(n):
            fam = fams[j % len(fams)]
            d = j // len(fams)                            # this family's deal number
            qs = fam["questions"]
            qid = qs[d % len(qs)]
            key = f"uinet22:{domain}:{qid}:{d}"
            units.append(dict(key=key, question=qid, collection=c, family=fam["family"], split=name, deal=d, rr=j,
                              seed=int_seed(key)))
    units.sort(key=lambda u: hashlib.sha256(u["key"].encode()).hexdigest())
    for i, u in enumerate(units):
        u["idx"] = i
    if len({u["key"] for u in units}) != len(units):
        raise SystemExit("duplicate unit keys")
    Path(out).write_text(json.dumps(dict(split=name, deals=deals, domain=domain,
                                         split_sha=hashlib.sha256(split_bytes).hexdigest(), units=units), indent=0) + "\n")
    per = {}
    for u in units:
        per[u["collection"]] = per.get(u["collection"], 0) + 1
    print(name, domain, len(units), "units", per)


if __name__ == "__main__":
    main()
