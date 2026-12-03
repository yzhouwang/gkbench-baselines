"""Convert gen_r.py's gzip JSON lines to uinet.gen's label format (.jsonl.zst, one zstd frame per episode).

    to_zst.py OUT.jsonl.zst --split NAME [--half] IN.jsonl.gz [...]     (anaconda Python: zstandard)
--half keeps the units whose sha256(key) ends in an even byte (the learning-curve check of PLAN.md §9).
Keeps only the units of split NAME (train, val or eval); a torn last row of an input ends that input. Keeps idx unique
across inputs (renumbered in input order) and writes a sidecar OUT.manifest.json with the inputs'
sha256, the episode and decision counts, and the keys.
"""
import gzip, hashlib, json, sys
from pathlib import Path
import zstandard as zstd


def main():
    out = Path(sys.argv[1])
    if sys.argv[2] != "--split":
        raise SystemExit("--split NAME is required")
    split, inputs = sys.argv[3], sys.argv[4:]
    half = inputs[:1] == ["--half"]
    if half:
        inputs = inputs[1:]
    cctx = zstd.ZstdCompressor(level=6)
    n_ep = n_dec = 0
    keys, ins = [], []
    with out.open("wb") as f:
        for path in inputs:
            ins.append(dict(path=path, sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest()))
            with gzip.open(path, "rt") as g:
                for line in g:
                    try:
                        ep = json.loads(line)
                    except json.JSONDecodeError:
                        break
                    if ep["split"] != split:
                        continue
                    if half and hashlib.sha256(ep["key"].encode()).digest()[-1] % 2:
                        continue
                    ep.pop("moves", None)
                    ep["idx"] = n_ep
                    for d in ep["decisions"]:
                        d.pop("p21", None)
                    f.write(cctx.compress((json.dumps(ep, ensure_ascii=False, separators=(",", ":")) + "\n").encode()))
                    n_ep += 1
                    n_dec += len(ep["decisions"])
                    keys.append(ep["key"])
    Path(str(out) + ".manifest.json").write_text(json.dumps(dict(split=split, half=half, inputs=ins, episodes=n_ep, decisions=n_dec, keys=keys)) + "\n")
    print(out, "episodes", n_ep, "decisions", n_dec)


if __name__ == "__main__":
    main()
