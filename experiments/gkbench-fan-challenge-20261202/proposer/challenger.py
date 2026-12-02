"""公共续行提名 / Public-continuation nomination for FanBudget."""
import json
from collections import Counter
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0, str(WORK / 'gkbench-baselines-release/algorithms'))
sys.path.insert(0, str(WORK / 'gkbench-p4-20261201/reveal'))
from ghl_fan_budget import FanBudget, Decision, WorldSearch, _Expired, canonical_world, decision_seed, fan_root_vectors, make_worlds
from options import _spec, card_features


def features(obs, legal, probs):
    """Each feature is a function of the public hand, attributes and UINet prior."""
    turn = obs['exam']['turn']
    length = max(1, obs['exam']['limit'])
    remaining = max(0., 1. - turn / length)
    plan = obs['exam']['plan']
    stamina = obs['num']['stamina'] / max(1, obs['num']['max_stamina'])
    rank = sorted(legal, key=lambda a: (-probs[a], a))
    result = []
    for action in legal:
        probability = max(probs[action], 1e-12)
        cat = action[0]
        f = (0., 0., 0., 0.)
        bottle = ''
        if cat == 'play':
            card = card_features(_spec(obs['hand'][action[1]]))
            f = (math.log1p(card.immediate)/3, card.payoff/5, card.setup/5, card.extra/4)
        if cat == 'drink':
            bottle = str(obs['drinks'][action[1]])
        core = np.array([cat=='play', cat=='end', cat=='drink', min(12., -math.log(probability))/4.,
                         probability, 1./(1.+rank.index(action)), *f])
        # Bottle mechanics are shared across idols and decks.
        code = ''.join(c for c in bottle.rsplit('-',1)[-1] if c.isdigit())
        b = int(code) % 48 if code else 0
        bottles = np.zeros(48)
        if cat == 'drink':
            bottles[b] = 1.
        result.append(np.r_[core, core*remaining, core*remaining**2, core*stamina,
                            core*(plan==1), core*(plan==2), core*(length-turn <= 2),
                            bottles,bottles*remaining])
    return np.array(result)


class Challenger(FanBudget):
    """Preserve the ordinary incumbent and challenge it with an optional paired third root."""
    name = 'ghl-fan-public-proposer'
    title = '公共续行提名搜索 / Public-Continuation Nomination'

    def __init__(self, threads=2):
        super().__init__(threads)
        artifact = json.loads((HERE / 'weights.json').read_text())
        self.weights_proposer = np.array(artifact['coef'])
        self.proposal_gate = artifact['proposal_gate']
        self.accept_margin = artifact['accept_margin']
        self.predicted = {}
        self.menu = ()

    def propose(self, obs, legal):
        menu, probs = super().propose(obs, legal)
        self.menu = tuple(menu[:2])
        self.predicted = {}
        if len(legal) > 2:
            scores = features(obs, legal, probs) @ self.weights_proposer
            self.predicted = dict(zip(legal, scores))
        return menu, probs

    def decide(self, ctx):
        before = time.monotonic()
        ans = super().decide(ctx)
        meta = ans.meta
        if meta.get('allocation') != 'ordinary' or meta.get('cutoff') or not self.predicted:
            return ans
        outside = [a for a in self.predicted if a not in self.menu and a[0] != 'end']
        if not outside:
            return ans
        deadline = getattr(ctx, 'deadline', None)
        if deadline is None and getattr(ctx, 'budget', 0):
            deadline = before + ctx.budget
        if deadline is not None:
            deadline -= .12
        # A plurality across re-determinized native plans nominates an outside action.
        # The independent training-family model only vetoes severe predicted losses.
        seed = decision_seed(ctx.obs) ^ 0x177766AC
        canonical = canonical_world(ctx.worlds(1)[0], seed)
        routes = make_worlds(canonical, seed, 'iid', count=6)
        screen = WorldSearch(self.threads, 6, deadline)
        try:
            screen.complete(routes)
        except _Expired:
            meta['cutoff'] = 1
            return ans
        meta['native_searches'] += screen.stats['native_searches']
        votes = Counter(tuple(line.path[0]) for line in routes if line.path)
        best_menu = max(self.predicted[a] for a in self.menu)
        eligible = [a for a in outside if votes[a] >= 2
                    and (votes[a] >= 4 or self.predicted[a] >= best_menu - .15)]
        if not eligible:
            return ans
        action = max(eligible, key=lambda a:(votes[a],self.predicted[a]))
        meta['proposer_votes'] = votes[action]
        values, stats = fan_root_vectors(ctx, [action], self.threads, deadline, worlds=16)
        meta['native_searches'] += stats['native_searches']
        meta['world_actions'] += stats['world_actions']
        meta['proposer_evaluated'] = int(action in values)
        meta['cutoff'] |= stats.get('cutoff', 0)
        if action in values:
            roots = dict(meta['root_values'])
            extra = sum(values[action])
            meta['root_values'].append((action,extra))
            meta['selected_roots'] += 1
            meta['completed_roots'] += 1
            if extra > roots[tuple(ans.action)] * math.exp(self.accept_margin):
                record = getattr(ctx, 'record_incumbent', None)
                if record:
                    record(action)
                meta['proposer_changed'] = 1
                return Decision(action,meta)
        return ans
