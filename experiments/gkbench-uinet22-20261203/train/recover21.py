"""Recover UINet 2.1's three members (m0 = G3a, m1 = G3b, m2 = G2 by the release's build order) from the released
ensemble ONNX as uinet.train checkpoints, and export each member alone to ONNX.

The release stores large weights as float16 (Cast to float32 at run time); the recovered weights are those float16
values in float32, i.e. exactly what the release computes with. Mapping: a parameter keeps its name under the
member prefix, except (a) weights the exporter folded into MatMul (transposed, found through the Add with the
bias), and (b) five constants the exporter named view / select_* (slot_pos, rel, type_emb rows, end_tok).
Check: the three members' ensemble (mean log-softmax) against onnxruntime on screens of random play.

    recover21.py ONNX OUT_DIR      (run with torch; GKMS_ROOT and PYTHONPATH as for uinet)
"""
import json, sys
from pathlib import Path
import numpy as np
import onnx, onnxruntime as ort, torch
from onnx import numpy_helper
from uinet.model import UINet, vocab_sizes, to_torch
from uinet.spec import vocab, encoder


def members(path):
    m = onnx.load(path)
    inits = {}
    for t in m.graph.initializer:
        inits[t.name[:-4] if t.name.endswith("_f16") else t.name] = numpy_helper.to_array(t).astype(np.float32)
    prod = {o: n for n in m.graph.node for o in n.output}

    def orig(x):
        if x in prod and prod[x].op_type == "Cast":
            i0 = prod[x].input[0]
            return i0[:-4] if i0.endswith("_f16") else i0
        return x
    vs = vocab_sizes(vocab("v2"), "v2")
    nets = []
    for idx in range(3):
        pre = f"m{idx}_"
        raw = {k[len(pre):]: a for k, a in inits.items() if k.startswith(pre)}
        sd = {k: torch.from_numpy(v.copy()) for k, v in raw.items() if not k.startswith(("val_", "view", "select_", "scalar_"))}
        for n in m.graph.node:
            if not (n.name.startswith(pre) and n.op_type == "Add"):
                continue
            a, b = orig(n.input[0]), orig(n.input[1])
            for mat_out, bias in ((n.input[0], b), (n.input[1], a)):
                if bias.startswith(pre) and (bias.endswith(".bias") or bias.endswith("_bias")):
                    pb = bias[len(pre):]
                    pw = pb[:-5] + (".weight" if pb.endswith(".bias") else "_weight")
                    mm = prod.get(mat_out)
                    if mm is not None and mm.op_type == "MatMul" and orig(mm.input[1]) in inits:
                        sd[pw] = torch.from_numpy(inits[orig(mm.input[1])].T.copy())
        d = raw["select_27"].shape[-1]
        sd["slot_pos.weight"] = torch.from_numpy(raw["view"].reshape(-1, raw["view"].shape[-1]).copy())
        sd["rel"] = torch.from_numpy(np.stack([raw["select_31"], raw["select_32"]], 0).copy())
        sd["type_emb.weight"] = torch.from_numpy(np.stack([raw["select_27"], np.zeros(d, np.float32), raw["select_29"],
                                                           raw["select_30"]], 0).copy())
        sd["end_tok"] = torch.from_numpy(raw["view_1"].reshape(d).copy())
        net = UINet(vs, "S", obs="v2")
        net.load_state_dict(sd, strict=True)
        net.eval()
        nets.append(net)
    return nets


def sample_screens(n, seed=0):
    import random
    from uinet.export import sample_obs
    return sample_obs(n, seed)


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    nets = members(src)
    enc = encoder("v2")
    sess = ort.InferenceSession(str(src), providers=["CPUExecutionProvider"])
    worst = 0.0
    agree = 0
    screens = sample_screens(200, seed=3)
    for obs in screens:
        x = enc.encode(obs)
        n = len(obs["legal"])
        with torch.no_grad():
            outs = [net(*to_torch(x)) for net in nets]
        ens = sum(torch.log_softmax(o[0][:, :n], -1) for o in outs) / 3.0
        lg, = sess.run(["logit"], {i.name: x[i.name] for i in sess.get_inputs()})
        worst = max(worst, float(np.max(np.abs(ens.numpy() - lg[:, :n]))))
        agree += int(np.argmax(ens.numpy()[0])) == int(np.argmax(lg[0, :n]))
    print(json.dumps(dict(screens=len(screens), worst_logit_diff=worst, argmax_agree=agree)))
    if worst > 1e-3 or agree != len(screens):
        raise SystemExit("recovered ensemble does not reproduce the release")
    from uinet.export import export, check
    for i, (name, net) in enumerate(zip(("G3a", "G3b", "G2"), nets)):
        torch.save({"state_dict": {k: v.detach().cpu() for k, v in net.state_dict().items()}, "size": "S", "obs": "v2",
                    "recovered_from": str(src), "member": i, "name": name}, out / f"m{i}-{name}.pt")
        onnx_out = out / f"m{i}-{name}.onnx"
        torch.onnx.export(net, tuple(to_torch(__import__("uinet.export", fromlist=["_padded"])._padded(enc.encode(screens[0])))),
                          str(onnx_out), input_names=list(__import__("uinet.export", fromlist=["input_names"]).input_names(enc.encode(screens[0]))),
                          output_names=["logit", "adv", "value"], dynamic_axes=__import__("uinet.export", fromlist=["DYN"]).DYN,
                          dynamo=False, opset_version=17)
        w, ms = check(net, enc, str(onnx_out), screens[:50])
        print(json.dumps(dict(member=i, name=name, export_worst=w, ms=ms)))


if __name__ == "__main__":
    main()
