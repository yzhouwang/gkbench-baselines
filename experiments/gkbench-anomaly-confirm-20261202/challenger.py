"""Anomaly public-continuation nomination. Other idol specialties use released FanBudget."""
import json
import sys
from pathlib import Path

WORK=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(WORK/'gkbench-fan-challenge-20261202'))
from proposer.challenger import Challenger as Nomination
from ghl_fan_budget import FanBudget
from gkbench import engine

class Challenger(Nomination):
    name="ghl-anomaly-nomination"
    title="Anomaly 扩招搜索 / Anomaly Candidate Search"
    about=dict(FanBudget.about,family=name,family_name=title)

    def __init__(self,threads=2):
        super().__init__(threads)
        effects={"PRODUCE_EXAM_EFFECT_TYPE_EXAM_CONCENTRATION","PRODUCE_EXAM_EFFECT_TYPE_EXAM_FULL_POWER"}
        cards=(engine.GKMS_ROOT/'GakumasCLI/ro/master/tables/IdolCard.jsonl').read_text().splitlines()
        self.anomaly={card['id'] for line in cards if (card:=json.loads(line)['decoded'])
                      and (card.get('examEffectType') or {}).get('name') in effects}
        if not self.anomaly:raise ValueError("Missing Anomaly idol master data")
        self.use_nomination=False

    def begin(self,ctx):
        super().begin(ctx)
        self.use_nomination=ctx.obs['exam']['idol'] in self.anomaly

    def propose(self,obs,legal):
        if self.use_nomination:
            return super().propose(obs,legal)
        return FanBudget.propose(self,obs,legal)

    def decide(self,ctx):
        if self.use_nomination:
            return super().decide(ctx)
        return FanBudget.decide(self,ctx)
