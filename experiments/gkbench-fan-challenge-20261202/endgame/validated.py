"""FanBudget plus independent public validation of late-game all-root proposals."""
from __future__ import annotations

from collections import Counter
import math
from pathlib import Path
from types import SimpleNamespace
import sys
import time

WORK = Path(__file__).resolve().parents[2]
for directory in (WORK/'gkbench-baselines-release/algorithms', WORK/'gkbench-public-continuation-20261202/planner'):
    if str(directory) not in sys.path:
        sys.path.insert(0,str(directory))

from batch_rollout import many
from conditional import Expired, Plain, world_stream
from ghl_fan_budget import Decision, FanBudget, canonical_world, decision_seed, fan_root_vectors


class Challenger(FanBudget):
    name = 'ghl-fan-validated-endgame'
    title = '终盘全动作提名与公开续行验证 / Validated Endgame Search'
    about = dict(FanBudget.about, family=name, family_name=title)

    def _greedy_action(self, obs):
        probabilities = self.net.probabilities(obs)
        legal = list(map(tuple, obs['legal']))
        return max(legal, key=dict(zip(legal, probabilities)).get)

    def decide(self, ctx):
        obs = ctx.obs
        legal = list(map(tuple,obs['legal']))
        if len(legal)<2 or int(obs['exam']['limit'])-int(obs['exam']['turn'])>3:
            return super().decide(ctx)
        start = time.monotonic()
        deadline = getattr(ctx,'deadline',None)
        if deadline is None:
            deadline = start + (getattr(ctx,'budget',None) or 10.)
        deadline = min(start+9.8,deadline-.15)
        seed = decision_seed(obs)
        base = canonical_world(ctx.worlds(1)[0],seed)
        record = getattr(ctx,'record_incumbent',None)
        wrapped = SimpleNamespace(obs=obs,worlds=lambda n:[base.clone()] if n==1 else [],
                                  record_incumbent=record,deadline=min(deadline,start+3.35))
        answer = super().decide(wrapped)
        keep = tuple(answer.action)
        meta = dict(answer.meta,validated=True,fan_action=keep,valid_changed=False)
        vectors, stats = fan_root_vectors(wrapped,legal,self.threads,min(deadline,start+6.8),
                                         worlds=16,seed=seed^0xDDA71C,mode='reverse')
        meta.update(discovery_roots=len(vectors),discovery_searches=stats['native_searches'],
                    discovery_cutoff=int(bool(stats.get('cutoff'))))
        if len(vectors) != len(legal):
            return Decision(keep,meta)
        def delta(action):
            return [math.log1p(s)-math.log1p(b) for s,b in zip(vectors[action],vectors[keep])]
        best = max([keep] + [a for a in legal if a != keep],key=lambda a:sum(delta(a)))
        gain = delta(best)
        meta.update(discovery_proposal=best,discovery_gain=sum(gain)/len(gain))
        if best==keep or sum(gain)<=0:
            return Decision(keep,meta)
        # All selection and world-level GNRPA calls finish before validation RNG
        # is sampled. Every validation continuation reads a fresh public UI.
        worlds = list(world_stream(base,obs,'validated-endgame/finalists/v1',16))
        public = SimpleNamespace(mode='old',prior=self.net,act=self._greedy_action)
        perf = Counter()
        try:
            incumbent,candidate=many(worlds,obs,[Plain(keep),Plain(best)],public,perf,deadline)
        except Expired:
            meta['validation_cutoff'] = 1
            return Decision(keep,meta)
        advantage = [math.log1p(v)-math.log1p(b) for b,v in zip(incumbent,candidate)]
        chosen = best if sum(advantage)>0 else keep
        meta.update(public_gain=sum(advantage)/len(advantage),validation_steps=perf['rollout_steps'],
                    validation_games=perf['terminal_rollouts'],valid_changed=chosen!=keep)
        if record:
            record(chosen)
        return Decision(chosen,meta)
