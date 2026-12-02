"""Run a card-for-card nomination while retaining FanBudget's drink and turn timing."""
from pathlib import Path
import sys
WORK=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(WORK/'gkbench-baselines-release/algorithms'),str(WORK/'gkbench-fan-challenge-20261202')]
from proposer.challenger import Challenger as Nomination
from ghl_fan_budget import Decision
from types import SimpleNamespace

class Challenger(Nomination):
    def decide(self,ctx):
        # Keep the actual FanBudget incumbent as a fallback if a later vote is vetoed.
        record=getattr(ctx,'record_incumbent',None)
        seen=[]
        def save(action):
            action=tuple(action)
            seen.append(action)
            if record and (len(seen)==1 or action[0]=='play' and seen[-2][0]=='play'):
                record(action)
        # Forward the public context without requiring __dict__ on the SDK object.
        proxy=SimpleNamespace(obs=ctx.obs,worlds=ctx.worlds,budget=getattr(ctx,'budget',0),
                              deadline=getattr(ctx,'deadline',None),record_incumbent=save)
        result=super().decide(proxy)
        if result.meta.get('proposer_changed'):
            roots=result.meta['root_values'][:-1]
            keep=min(((tuple(a),v) for a,v in roots),key=lambda pair:(-pair[1],pair[0]))[0]
            if keep[0]!='play' or result.action[0]!='play':
                result.meta.update(card_only_veto=1)
                result=Decision(keep,result.meta)
        if record:record(result.action)
        return result
