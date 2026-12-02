"""Three public successor actions after an identical forced setup.

A executes the old frozen contingent rule (or released UINet on a miss).
B and C have the same two-action cap, terminal policy, world stream, objective,
deadline, and deterministic tie break. B may replace the network's second
nomination with a matching GNRPA hint. Neither replan arm sees a real suffix.
"""
from collections import Counter
import math
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
for folder in ("gkbench-public-continuation-20261202/learn", "gkbench-public-continuation-20261202/planner"):
    sys.path.insert(0, str(WORK / folder))

from batch_rollout import many
from conditional import (
    Cursor, Expired, FOLLOWUPS, Plain, canonical_world, check,
    decision_seed, propose, world_stream,
)
from public_policy import PublicPolicy

SELECTION_DOMAIN = "replan-next-free-r67/paired-selection-v1"
BLOCK = 2


def create_policy(threads=2):
    return PublicPolicy(mode="old", threads=threads)


def build_hint(root_obs, sanitized_world, forced_action, *, deadline=None, policy=None):
    """Prepare the same forced-root GNRPA option as the archived setup intervention."""
    start, cpu = time.monotonic(), time.process_time()
    policy = create_policy() if policy is None else policy
    root = tuple(forced_action)
    legal = list(map(tuple, root_obs["legal"]))
    if root not in legal:
        raise ValueError("The setup action is illegal on the public root")
    stats = Counter()
    plan = Plain(root)
    try:
        stop = deadline - 0.25 if deadline is not None else None
        check(stop)
        canonical = canonical_world(sanitized_world.clone(), decision_seed(root_obs))
        ranked = [root] + [a for a in policy.rank(root_obs) if a != root]
        candidates = propose(canonical, root_obs, policy, stats, deadline=stop, ranking=ranked)
        check(stop)
        plan = next((p for p in candidates if p.root == root and p.rules), plan)
    except Expired:
        stats["cutoff"] = 1
    stats["rules"] = len(plan.rules)
    stats["cpu"] = time.process_time() - cpu
    stats["wall"] = time.monotonic() - start
    return Cursor(plan, root_obs), dict(stats)


def consume_hint(cursor, obs):
    """Apply to every post-root decision in order, including any forced decisions."""
    start, cpu = time.monotonic(), time.process_time()
    stats = Counter()
    action = None
    if cursor.depth < FOLLOWUPS:
        action = cursor.next(obs, stats)
    else:
        stats["expired"] = 1
    if action is not None and tuple(action) not in map(tuple, obs["legal"]):
        raise ValueError("A retained hint must resolve to a legal action on this screen")
    stats["depth"] = cursor.depth
    stats["cpu"] = time.process_time() - cpu
    stats["wall"] = time.monotonic() - start
    return action, dict(stats)


def shortlist(ranked, hint, arm):
    """Network top two except when B has a distinct legal nomination outside them."""
    if arm not in ("B", "C"):
        raise ValueError(arm)
    if len(ranked) < 2:
        raise ValueError("Expected a non-forced decision")
    if hint is not None and hint not in ranked:
        raise ValueError("Unresolved public hint")
    if arm == "B" and hint is not None and hint != ranked[0]:
        return [ranked[0], hint]
    return list(ranked[:2])


def replan(obs, sanitized_world, hint, arm, policy, worlds, seconds):
    start, cpu = time.monotonic(), time.process_time()
    deadline = start + max(0., seconds - .25)
    ranked = policy.rank(obs)
    menu = shortlist(ranked, hint, arm)
    action = menu[0]
    stats = Counter()
    block_winners = []
    completed = 0
    totals = [0., 0.]
    try:
        check(deadline)
        canonical = canonical_world(sanitized_world.clone(), decision_seed(obs))
        stream = world_stream(canonical, obs, SELECTION_DOMAIN, worlds)
        # Every arm starts with an empty cache. Reusing exact public states
        # inside an arm is allowed; runtimes cannot borrow other arms' work.
        cache = {}
        for _ in range(worlds // BLOCK):
            check(deadline)
            block_worlds = [next(stream) for _ in range(BLOCK)]
            scores = many(block_worlds, obs, [Plain(a) for a in menu],
                          policy, stats=stats, deadline=deadline, cache=cache)
            check(deadline)
            if len(scores) != len(menu) or any(len(v) != BLOCK for v in scores):
                raise ValueError("Incomplete action-world comparison")
            for j, vector in enumerate(scores):
                if any(s < 0 or not math.isfinite(s) for s in vector):
                    raise ValueError("Invalid terminal score")
                totals[j] += sum(math.log1p(s) for s in vector)
            completed += BLOCK
            action = menu[int(totals[1] > totals[0])]
            block_winners.append(action)
    except Expired:
        stats["cutoff"] = 1
    elapsed = time.monotonic() - start
    stats.update(completed_worlds=completed, completed_blocks=completed//BLOCK,
                 full_comparison=int(completed==worlds), hard_overrun=int(elapsed>seconds))
    return action, dict(stats, menu=menu, hint_rank=ranked.index(hint)+1 if hint is not None else None,
                        menu_changed=menu!=list(ranked[:2]), block_winners=block_winners,
                        total_log1p=totals, cpu=time.process_time()-cpu, wall=elapsed)


def choose(obs, sanitized_world, hint, *, threads=2, order=("B", "C"),
           worlds=4, seconds=10, policy=None):
    """Execute a separate, independently timed decision for both replan policies."""
    if len(order) != 2 or set(order) != {"B", "C"}:
        raise ValueError("Run B and C exactly once")
    if worlds < BLOCK or worlds % BLOCK or seconds <= 0:
        raise ValueError("Expected positive seconds and complete two-world blocks")
    policy = create_policy(threads) if policy is None else policy
    hint = tuple(hint) if hint is not None else None
    start, cpu = time.monotonic(), time.process_time()
    a = tuple(policy.act(obs)) if hint is None else hint
    actions = {"A": a}
    metrics = {"A": {"matched":hint is not None, "cpu":time.process_time()-cpu,
                     "wall":time.monotonic()-start}}
    for arm in order:
        actions[arm], metrics[arm] = replan(obs, sanitized_world, hint, arm, policy,
                                            worlds, seconds)
    if metrics["B"]["menu"] == metrics["C"]["menu"]:
        n = min(metrics[k]["completed_blocks"] for k in ("B","C"))
        if metrics["B"]["block_winners"][:n] != metrics["C"]["block_winners"][:n]:
            raise ValueError("Identical common menus and complete blocks changed the choice")
    return {"actions":actions, "metrics":metrics}
