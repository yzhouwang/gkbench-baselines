"""Share network predictions across identical public screens within one root search."""
import json

from rls.core import Runner
from runtime.s2.screen import public_screen


class GroupedRunner(Runner):
    def __init__(self, net, batch):
        super().__init__(net, batch)
        self.cache = {}
        self.hits = 0
        self.misses = 0

    def observation(self, battle):
        obs = json.loads(public_screen(battle.session))
        obs["exam"] = {**battle.exam, **obs["exam"]}
        obs["played"] = list(battle.played)
        return obs

    def forward(self, obs_list):
        # Use the entire ordered screen, including the legal list; predictions are
        # independent of a sampled world's private order and of its trajectory.
        keys = [json.dumps(obs, ensure_ascii=False, separators=(",", ":")) for obs in obs_list]
        missing = {}
        for key, obs in zip(keys, obs_list):
            if key not in self.cache:
                missing.setdefault(key, obs)
        if missing:
            logits, values = super().forward(list(missing.values()))
            for (key, obs), logit, value in zip(missing.items(), logits, values):
                self.cache[key] = (logit[:len(obs["legal"])], value)
        reused = len(keys) - len(missing)
        self.hits += reused
        self.misses += len(missing)
        self.evals += reused  # Search budgets count logical worlds regardless of sharing.
        results = [self.cache[key] for key in keys]
        return [row[0] for row in results], [row[1] for row in results]
