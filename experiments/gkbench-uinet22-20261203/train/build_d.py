"""PILOT.md §5: a pilot network's ONNX, exactly as train/build.py builds 2.2's (each member exported alone, legacy
exporter, opset 17; the group's ensemble builder, float16 weights; logit x 1/T) but for any number of members (the
pilot exports single networks). Checked against the float32 PyTorch network(s) on 500 validation screens of the
pilot's validation units (split "val" of gen_d.py's rows, sha256 order): worst |dp| < 2e-3, and argmax, top-two set
and neff band the same on >= 99 %.

    train/env.sh train/build_d.py OUTDIR NAME T VAL.jsonl.gz CK.pt [CK2.pt ...]
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnx import helper, numpy_helper

from uinet import engine
from uinet.export import DYN, _padded, input_names
from uinet.model import from_checkpoint, to_torch
from uinet.spec import encoder

sys.path.insert(0, "<rules-67 GKMS_ROOT>/GKMSUINet/tools")
from build_preview import ensemble_onnx  # noqa: E402  (read-only use)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def band(p):
    neff = float(np.exp(-(p * np.log(np.maximum(p, 1e-30))).sum()))
    return 0 if neff < 1.25 else (2 if neff > 2.5 else 1)


def main():
    outdir, name, T, val = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sys.argv[4]
    cks = sys.argv[5:]
    want = 500
    outdir.mkdir(parents=True, exist_ok=True)
    engine.setup()
    enc = encoder("v2")
    screens = []
    with gzip.open(val, "rt") as fh:
        for line in fh:
            ep = json.loads(line)
            if ep.get("split") != "val":
                continue
            for d in ep["decisions"]:
                if len(d["obs"]["legal"]) > 1:
                    screens.append((hashlib.sha256(f"uinet22:build-d:{ep['key']}:{d['i']}".encode()).hexdigest(), d["obs"]))
    screens = [o for _, o in sorted(screens, key=lambda t: t[0])[:want]]
    if len(screens) != want:
        raise SystemExit(f"need {want} validation screens")
    nets, members = [], []
    for i, ck in enumerate(cks):
        net = from_checkpoint(torch.load(ck, map_location="cpu", weights_only=False)).eval()
        nets.append(net)
        dst = outdir / f"{name}-m{i}.onnx"
        ex = _padded(enc.encode(screens[0]))
        torch.onnx.export(net, tuple(to_torch(ex)), str(dst), input_names=input_names(ex),
                          output_names=["logit", "adv", "value"], dynamic_axes=DYN, dynamo=False, opset_version=17)
        members.append(dst)
    raw = outdir / f"{name}-raw.onnx"
    ensemble_onnx(members, raw, fp16=True)
    m = onnx.load(str(raw))
    node = next(n for n in m.graph.node if list(n.output) == ["logit"])
    node.output[0] = "logit_mean"
    m.graph.initializer.append(numpy_helper.from_array(np.asarray(1.0 / T, np.float32), "inv_T"))
    m.graph.node.append(helper.make_node("Mul", ["logit_mean", "inv_T"], ["logit"], name="temperature"))
    onnx.checker.check_model(m)
    final = outdir / f"{name}.onnx"
    onnx.save(m, str(final))
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    sess = ort.InferenceSession(str(final), so, providers=["CPUExecutionProvider"])
    worst, am, top2, bands = 0.0, 0, 0, 0
    N = len(screens)
    for o in screens:
        x = enc.encode(o)
        n = len(o["legal"])
        legal = [tuple(a) for a in o["legal"]]
        with torch.no_grad():
            lp = sum(torch.log_softmax(net(*to_torch(x))[0][0, :n].float(), -1) for net in nets) / len(nets)
        s = lp.numpy() / T
        pr = np.exp(s - s.max()); pr /= pr.sum()
        lg, = sess.run(["logit"], {k: x[k] for k in input_names(x)})
        s2 = lg[0, :n]
        po = np.exp(s2 - s2.max()); po /= po.sum()
        worst = max(worst, float(np.abs(pr - po).max()))
        am += int(np.argmax(pr) == np.argmax(po))
        t_a = set(sorted(range(n), key=lambda i: (-pr[i], legal[i]))[:2])
        t_b = set(sorted(range(n), key=lambda i: (-po[i], legal[i]))[:2])
        top2 += int(t_a == t_b)
        bands += int(band(pr) == band(po))
    res = dict(name=name, T=T, members=[str(c) for c in cks], member_onnx={str(p): sha(p) for p in members},
               onnx=str(final), sha256=sha(final), screens=N, worst_abs_dp=worst, argmax=am / N, top2=top2 / N,
               band=bands / N)
    res["passed"] = worst < 2e-3 and min(res["argmax"], res["top2"], res["band"]) >= 0.99
    (outdir / f"{name}.build.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res))
    if not res["passed"]:
        raise SystemExit("export check failed")


if __name__ == "__main__":
    main()
