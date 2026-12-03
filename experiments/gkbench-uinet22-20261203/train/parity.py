"""Encoder parity: the training path (uinet.encode2 compact rows, feature table, PyTorch members) against the public
path that FanBudget's proposer runs (gkms_uinet package, release ONNX), on every labelled screen of the given files.

For each decision, the three recovered members' mean log-softmax over the legal moves is compared with p21, the
release ensemble's probabilities that gen_r recorded from the public path. Pass: worst |dp| < 1e-3 (p21 is rounded to
6 decimals; the release is float16-weighted) and the same argmax on every screen.

usage: train/env.sh train/parity.py MODELDIR LABELS.jsonl.gz [...]
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import torch

from uinet import engine
from uinet.encode2 import collate
from uinet.model import from_checkpoint, table_tensors, to_torch_compact
from uinet.spec import encoder


def episodes(path):
    with gzip.open(path, "rt") as fh:
        try:
            for line in fh:
                if line.strip():
                    yield json.loads(line)
        except (EOFError, OSError):
            return


def main():
    mdir, paths = Path(sys.argv[1]), sys.argv[2:]
    engine.setup()
    members = [from_checkpoint(torch.load(mdir / n, map_location="cpu", weights_only=False)).eval()
               for n in ("m0-G3a.pt", "m1-G3b.pt", "m2-G2.pt")]
    enc = encoder("v2")
    rows, p21 = [], []
    for p in paths:
        for ep in episodes(p):
            for d in ep["decisions"]:
                rows.append(enc.compact(d["obs"]))
                p21.append(np.asarray(d["p21"]))
    table_t = table_tensors(enc.table, "cpu")
    worst, agree, n = 0.0, 0, 0
    for i in range(0, len(rows), 64):
        chunk = rows[i:i + 64]
        batch = collate(chunk, None, gather=False)
        x = to_torch_compact(batch)
        with torch.no_grad():
            lp = sum(torch.log_softmax(m.forward_table(table_t, *x)[0].float(), -1) for m in members) / 3
        for b, ref in enumerate(p21[i:i + 64]):
            s = lp[b, :len(ref)].numpy()
            q = np.exp(s - s.max())
            q /= q.sum()
            worst = max(worst, float(np.abs(q - ref).max()))
            agree += int(np.argmax(q) == np.argmax(ref))
            n += 1
    ok = worst < 1e-3 and agree == n
    print(json.dumps({"screens": n, "worst_abs_dp": worst, "argmax_agree": agree, "pass": ok}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
