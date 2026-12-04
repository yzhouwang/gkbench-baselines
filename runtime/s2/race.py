"""Paired root elimination using the frozen two-component score-gap prior."""
import math
import statistics


def mix_post(dhat, se2, mu0, w, t1, t2):
    """Posterior mean and variance of an advantage measured as DHAT (variance SE2) under the two-scale normal prior
    w N(MU0, t1^2) + (1 - w) N(MU0, t2^2)."""
    ms, vs, ws = [], [], []
    for wc, t in ((w, t1), (1 - w, t2)):
        v = t * t + se2
        ws.append(wc * math.exp(-0.5 * (dhat - mu0) ** 2 / v) / math.sqrt(v))
        k = t * t / v
        ms.append(mu0 + k * (dhat - mu0))
        vs.append(k * se2)
    tot = ws[0] + ws[1]
    if tot <= 0:
        return ms[1], vs[1]
    p1 = ws[0] / tot
    m = p1 * ms[0] + (1 - p1) * ms[1]
    return m, p1 * (vs[0] + (ms[0] - m) ** 2) + (1 - p1) * (vs[1] + (ms[1] - m) ** 2)


def race_look(alive, totals, logits):
    """Rank actions by their paired gain relative to the first surviving nominee.

    The logit gap sets the prior mean. After each block, retain the leader and
    at most one rival within half a posterior standard deviation of the leader.
    """
    ref = alive[0]
    n = len(totals[ref])
    scale = max(statistics.fmean(sum(totals[a]) / n for a in alive), 1.0)
    post, var = {ref: 0.0}, {ref: 0.0}
    for a in alive[1:]:
        dd = [(totals[a][i] + totals[a][i + 1] - totals[ref][i] - totals[ref][i + 1]) / 2 / scale
              for i in range(0, n, 2)]
        se2 = statistics.variance(dd) / len(dd) if len(dd) > 1 else 1e9
        mu0 = 0.024 * (logits[a] - logits[ref])
        if ref[0] == "play" and a[0] == "drink":
            mu0 -= 0.019
        elif ref[0] == "drink" and a[0] == "play":
            mu0 += 0.019
        post[a], var[a] = mix_post(statistics.fmean(dd), se2, mu0, 0.79, 0.044, 0.226)
    lead = max(alive, key=lambda a: (post[a], -alive.index(a)))
    keep = []
    for a in alive:
        s2 = math.sqrt(var[a] + var[lead])
        if a == lead or s2 <= 0 or (post[lead] - post[a]) / s2 < 0.5:
            keep.append(a)
    if len(keep) > 2:
        # the leader and the next by posterior mean (the earlier move on a tie), in the proposer's order
        rest = sorted((a for a in keep if a != lead), key=lambda a: (-post[a], alive.index(a)))[:1]
        keep = [a for a in alive if a == lead or a in rest]
    return lead, keep, post, var
