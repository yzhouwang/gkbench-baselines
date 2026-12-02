"""Route a public idol specialty to the frozen neural policy or release FanBudget."""
import json
from pathlib import Path
from ghl_fan_budget import FanBudget
from gkbench.algos.base import Decision

class Challenger(FanBudget):
    def __init__(self,threads=2):
        from gkbench import engine
        super().__init__(threads=threads)
        specs=set(json.loads(Path(__file__).with_name("routing-specs.json").read_text()))
        table=engine.GKMS_ROOT / 'GakumasCLI/ro/master/tables/IdolCard.jsonl'
        self.routed=set()
        for line in table.read_text().splitlines():
            row=json.loads(line).get('decoded')
            if row and row.get('examEffectType',{}).get('name','').removeprefix('PRODUCE_EXAM_EFFECT_TYPE_EXAM_') in specs:
                self.routed.add(row['id'])

    def decide(self,ctx):
        if ctx.obs['exam']['idol'] not in self.routed:
            return super().decide(ctx)
        p=self.net.probabilities(ctx.obs)
        best=max(range(len(p)),key=p.__getitem__)
        return Decision(tuple(ctx.obs['legal'][best]),dict(neural_route=1,native_searches=0,world_actions=0))
