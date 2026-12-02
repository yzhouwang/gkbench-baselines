"""Public three-decision options mined from GNRPA routes and verified on fresh worlds."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time

WS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WS / 'gkbench-baselines-release/algorithms'))
from ghl_p3 import canonical_world, decision_seed
from gkbench.algos.base import Decision

PROPOSAL_WORLDS = 3
VALIDATION_WORLDS = 2
TRANSITIONS = 2500
FOLLOWUPS = 2


class Expired(Exception):
    pass


def check(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise Expired()


def card_key(card):
    return (card['id'], card.get('u', 0), tuple(map(tuple, card.get('c', ()))), tuple(card.get('g', ())))


def hand(obs):
    return tuple(sorted(card_key(card) for card in obs['hand']))


def intent(obs, action):
    kind = action[0]
    if kind == 'play':
        return kind, card_key(obs['hand'][action[1]])
    if kind == 'drink':
        return kind, obs['drinks'][action[1]]
    if kind == 'end':
        return (kind,)
    raise ValueError(f'Unsupported exam action {action}')


@dataclass(frozen=True)
class Rule:
    history: tuple
    turn_delta: int
    cards: tuple
    move: tuple


@dataclass(frozen=True)
class Plain:
    root: tuple
    rules: tuple = ()


@dataclass(frozen=True)
class Plan:
    root: tuple
    rules: tuple


class Cursor:
    """Two-step suffix. It sees current public cards and which intents it executed."""
    def __init__(self, plan, obs):
        self.plan = plan
        self.start_turn = obs['exam']['turn']
        self.previous_hand = hand(obs)
        self.history = ()
        self.depth = 0
        self.abandoned = False

    def next(self, obs, stats):
        cards = hand(obs)
        newly_visible = bool(Counter(cards) - Counter(self.previous_hand))
        self.previous_hand = cards
        self.depth += 1
        if not self.plan.rules or self.abandoned:
            return None
        stats['option_opportunities'] += 1
        stats['post_draw_opportunities'] += int(newly_visible)
        by_intent = {}
        for act in map(tuple, obs['legal']):
            by_intent.setdefault(intent(obs, act), act)
        turn_delta = obs['exam']['turn'] - self.start_turn
        votes = Counter()
        exact_match = False
        for rule in self.plan.rules:
            if rule.history != self.history or rule.turn_delta != turn_delta or rule.move not in by_intent:
                continue
            intersection = sum((Counter(cards) & Counter(rule.cards)).values())
            if not intersection and cards != rule.cards:
                continue
            # For equal vote counts a matching observation gives more weight to its demonstrated action.
            union = len(cards) + len(rule.cards) - intersection
            votes[rule.move] += 1. + intersection / max(union, 1)
            exact_match |= rule.cards == cards
        if not votes:
            self.abandoned = True
            stats['option_fallbacks'] += 1
            return None
        chosen = min(votes, key=lambda a: (-votes[a], a))
        self.history += (chosen,)
        stats['option_hits'] += 1
        stats['post_draw_hits'] += int(newly_visible)
        stats['unseen_hand_hits'] += int(not exact_match)
        return by_intent[chosen]


def battle_view(world, obs):
    """Construct the stock UI projection with its public played-card and turn history."""
    from uinet.env import Battle
    b = object.__new__(Battle)
    b.session = world
    b.exam = obs['exam']
    b.played = list(obs['played'])
    b._turn = world.turn
    b.steps = int(obs.get('i', 0))
    return b


def view(b):
    obs = b.obs()
    obs['i'] = b.steps
    return obs


def world_stream(canonical, obs, domain, count):
    """Separate deterministic namespaces are used for discovery, selection, and final reporting."""
    from uinet.teacher import Teacher
    seed = decision_seed(obs)
    rng = random.Random(hashlib.sha256(f'public-options/v1/{domain}/{seed}'.encode()).digest())
    teacher = Teacher(mode='ui')
    for _ in range(count):
        yield teacher._world(canonical, rng.getrandbits(32) or 1, rng.getrandbits(32))


def proposal_route(world, seed, stats):
    from uinet import engine
    from uinet.teacher import search
    worker = search()
    worker._cache = None
    route, metrics = worker.policy_search(world, transitions=TRANSITIONS, seed=seed,
                                          prior=engine.prior(), stabilization=3)
    stats['native_searches'] += 1
    stats['native_expansions'] += metrics['expansions']
    if metrics['status'] != 0 or not route:
        stats['native_misses'] += 1
        return ()
    return tuple(map(tuple, route))


def propose(canonical, obs, policy, stats=None, deadline=None, ranking=None):
    """All route learning and candidate nomination is over discovery worlds only."""
    stats = Counter() if stats is None else stats
    ranked = policy.rank(obs) if ranking is None else ranking
    base = tuple(ranked[0])
    worlds = list(world_stream(canonical, obs, 'proposal', PROPOSAL_WORLDS))
    roots = Counter()
    lines = []
    for index, world in enumerate(worlds):
        check(deadline)
        path = proposal_route(world, 700+index, stats)
        lines.append(path)
        if path:
            if path[0] not in ranked:
                raise ValueError('Native proposal violates public legal menu')
            roots[path[0]] += 1
    other = min((a for a in ranked if a != base), key=lambda a: (-roots[a], ranked.index(a)), default=None)
    nominees = [base] if other is None else [base, other]
    candidates = [Plain(base)]
    for root in nominees:
        rules = []
        for index, (world, path) in enumerate(zip(worlds, lines)):
            check(deadline)
            b = battle_view(world.clone(), obs)
            b.step(root)
            if b.finished:
                continue
            suffix = path[1:] if path and path[0] == root else proposal_route(b.session, 900+index, stats)
            history = ()
            for act in suffix[:FOLLOWUPS]:
                child = view(b)
                if act not in map(tuple, child['legal']):
                    raise ValueError('Non-executable native route on its own proposal world')
                move = intent(child, act)
                rules.append(Rule(history, child['exam']['turn']-obs['exam']['turn'], hand(child), move))
                history += (move,)
                b.step(act)
                if b.finished:
                    break
        if rules or root != base:
            candidates.append(Plan(root, tuple(rules)))
    stats['outside_top_two_nominated'] += int(other is not None and ranked.index(other) >= 2)
    return tuple(candidates)


def public_action(obs, policy, cache, stats):
    if len(obs['legal']) == 1:
        return tuple(obs['legal'][0])
    if cache is None:
        return tuple(policy.act(obs))
    key = json.dumps(obs, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    if key not in cache:
        cache[key] = tuple(policy.act(obs))
        stats['policy_evaluations'] += 1
    else:
        stats['policy_cache_hits'] += 1
    return cache[key]


def rollout(world, obs, plan, policy, *, stats=None, cache=None, deadline=None):
    """Execute a complete frozen public controller to terminal on a cloned scoring world."""
    stats = Counter() if stats is None else stats
    b = battle_view(world.clone(), obs)
    c = Cursor(plan, obs)
    b.step(plan.root)
    steps = 1
    while not b.finished:
        check(deadline)
        child = view(b)
        act = c.next(child, stats) if c.depth < FOLLOWUPS else None
        if act is None:
            act = public_action(child, policy, cache, stats)
        b.step(act)
        steps += 1
        if steps >= 1024:
            raise RuntimeError('Nonterminating public rollout')
    stats['rollout_steps'] += steps
    stats['terminal_rollouts'] += 1
    return b.score


class ConditionalPlanner:
    def __init__(self, policy):
        self.policy = policy
        self.remaining = None

    def begin(self, ctx):
        self.remaining = None

    def decide(self, ctx):
        start = time.perf_counter()
        obs = ctx.obs
        stats = Counter()
        def answer(action):
            stats['planner_wall_seconds'] = time.perf_counter()-start
            return Decision(tuple(action), dict(stats))

        if self.remaining is not None:
            cursor = self.remaining
            stats['committed_followups'] = 1
            action = cursor.next(obs, stats)
            if action is None:
                action = self.policy.act(obs)
            if cursor.depth == FOLLOWUPS:
                self.remaining = None
            return answer(action)
        if len(obs['legal']) == 1:
            stats['forced'] = 1
            return answer(obs['legal'][0])

        ranked = self.policy.rank(obs)
        incumbent = Plain(tuple(ranked[0]))
        if getattr(ctx, 'record_incumbent', None):
            ctx.record_incumbent(incumbent.root)
        hard = getattr(ctx, 'deadline', None)
        deadline = hard-.18 if hard else None
        stats['planning_decisions'] = 1
        try:
            check(deadline)
            canonical = canonical_world(ctx.worlds(1)[0], decision_seed(obs))
            plans = propose(canonical, obs, self.policy, stats, deadline, ranked)
            # A candidate may never access the scoring decks that will next be drawn.
            worlds = list(world_stream(canonical, obs, 'selection', VALIDATION_WORLDS))
            cache = {}
            totals = []
            validation = Counter()
            for plan in plans:
                scores = [rollout(w, obs, plan, self.policy, stats=validation, cache=cache, deadline=deadline)
                          for w in worlds]
                totals.append(sum(math.log1p(s) for s in scores))
            check(deadline)
            best = max(range(len(plans)), key=totals.__getitem__)
            incumbent = plans[best]
            stats['complete_comparisons'] = 1
            stats['selected_plan'] = int(best != 0)
            stats['selected_plan_rules'] = len(incumbent.rules)
            stats['root_changed'] = int(incumbent.root != ranked[0])
            stats['selected_root_rank'] = ranked.index(incumbent.root)+1
        except Expired:
            stats['cutoff'] = 1
        if 'validation' in locals():
            stats.update({'validation_'+k: v for k, v in validation.items()})
        self.remaining = Cursor(incumbent, obs)
        return answer(incumbent.root)
