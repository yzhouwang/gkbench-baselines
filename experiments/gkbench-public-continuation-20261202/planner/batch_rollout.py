"""Evaluate frozen options across matched worlds, amortizing neural inference over active paths."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

WS=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(WS/'gkbench-p4-20261201/reveal/neural'))
sys.path.insert(0,str(WS/'gkbench-p4-20261201/reveal'))
from net import padded_feeds


def evaluate_network(policy, screens, stats, cache, check, deadline):
    keys = [json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False) for o in screens]
    missing = {k:o for k,o in zip(keys,screens) if k not in cache}
    stats['policy_cache_hits'] += len(keys)-len(missing)
    for k,o in list(missing.items()):
        if len(o['legal']) == 1:
            cache[k] = tuple(o['legal'][0])
            del missing[k]
    net = policy.prior.policy
    names = ['logit'] if policy.mode=='old' else ['logit','adv']
    items = list(missing.items())
    for start in range(0,len(items),8):
        check(deadline)
        batch = items[start:start+8]
        feeds = [net.encode(o,net.f) for _,o in batch]
        feed = padded_feeds([{k:f[k] for k in net.inputs} for f in feeds])
        result = net.sess.run(names, feed, policy.prior.run_options)
        stats['policy_batches'] += 1
        stats['policy_evaluations'] += len(batch)
        for j,(key,obs) in enumerate(batch):
            legal = list(map(tuple,obs['legal']))
            logits = result[0][j,:len(legal)].astype(float)
            scores = logits
            if policy.mode == 'new':
                from public_policy import action_features
                adv = result[1][j,:len(legal)].astype(float)
                model = policy.load()
                scores = (action_features(obs,legal,logits,adv) @ model['action_coef']
                          + model['prior_strength']*(logits-logits.max()))
            rank = np.argsort(-scores, kind='stable')
            if scores[rank[0]] - scores[rank[1]] < 1e-4:
                cache[key] = tuple(policy.act(obs))
                stats['near_ties'] += 1
            else:
                cache[key] = legal[int(rank[0])]
    return [cache[k] for k in keys]


def many(worlds, obs, plans, policy, stats=None, deadline=None, cache=None):
    from conditional import Cursor, battle_view, check, view, FOLLOWUPS
    stats = Counter() if stats is None else stats
    cache = {} if cache is None else cache
    lanes = []
    for plan in plans:
        for w in worlds:
            b = battle_view(w.clone(),obs)
            b.step(plan.root)
            lanes.append((b,Cursor(plan,obs)))
    stats['rollout_steps'] += len(lanes)
    for _ in range(1024):
        active = [(b,c) for b,c in lanes if not b.finished]
        if not active:
            break
        check(deadline)
        pending,screens = [],[]
        for b,c in active:
            child = view(b)
            a = c.next(child,stats) if c.depth<FOLLOWUPS else None
            if a is None:
                pending.append(b)
                screens.append(child)
            else:
                b.step(a)
        if pending:
            actions = evaluate_network(policy,screens,stats,cache,check,deadline)
            for b,a in zip(pending,actions):
                b.step(a)
        stats['rollout_steps'] += len(active)
    else:
        raise ValueError('Nonterminating public validation')
    stats['terminal_rollouts'] += len(lanes)
    n=len(worlds)
    return [[b.score for b,c in lanes[i*n:(i+1)*n]] for i in range(len(plans))]
