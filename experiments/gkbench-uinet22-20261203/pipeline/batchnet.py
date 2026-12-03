"""Batched inference of a UINet v2 ONNX on many screens at once (zero padding, as the trainer's collate pads).

batch_probabilities(net, obs_list) -> list of probability lists over each screen's legal moves.
Checked against one-at-a-time inference by check_batch (max |logit diff| reported; argmax must agree).
"""
from __future__ import annotations

import numpy as np


def stack(xs: list[dict], names) -> dict:
    out = {}
    for k in names:
        arrs = [x[k] for x in xs]
        shape = [len(arrs)] + [max(a.shape[d] for a in arrs) for d in range(1, arrs[0].ndim)]
        z = np.zeros(shape, arrs[0].dtype)
        for b, a in enumerate(arrs):
            z[(b,) + tuple(slice(0, s) for s in a.shape[1:])] = a[0]
        out[k] = z
    return out


def logits(net, obs_list):
    p = net.policy
    xs = [p.encode(o, p.f) for o in obs_list]
    lg, = p.sess.run(["logit"], stack(xs, p.inputs), net.run_options)
    return [lg[b, :len(o["legal"])] for b, o in enumerate(obs_list)]


def batch_probabilities(net, obs_list):
    out = []
    for s in logits(net, obs_list):
        w = np.exp(s - s.max())
        out.append((w / w.sum()).tolist())
    return out


def greedy_batch(net, obs_list):
    res = []
    for o, s in zip(obs_list, logits(net, obs_list)):
        legal = [tuple(a) for a in o["legal"]]
        res.append(min(range(len(legal)), key=lambda i: (-float(s[i]), legal[i])))
    return res


def check_batch(net, obs_list):
    single = [net.policy.sess.run(["logit"], {k: x[k] for k in net.policy.inputs}, net.run_options)[0][0, :len(o["legal"])]
              for o, x in ((o, net.policy.encode(o, net.policy.f)) for o in obs_list)]
    batched = logits(net, obs_list)
    worst = max(float(np.max(np.abs(a - b))) for a, b in zip(single, batched))
    agree = sum(int(np.argmax(a)) == int(np.argmax(b)) for a, b in zip(single, batched))
    return worst, agree, len(obs_list)
