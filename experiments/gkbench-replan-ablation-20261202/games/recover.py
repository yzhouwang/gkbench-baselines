"""Separate sensitivity analysis with a legal incumbent on one specific native search refusal."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import json
import multiprocessing as mp
import time
import play as trial
from play import ARMS,HERE,PANEL,PANEL_SHA,OneIntervention,read,runner

QID='AS-FQ4W53WN'
SLOT=0
TOKEN='card_enchant-e_trigger-exam_stance_change_full_power-1-g_effect-lesson_add-30'
OUTPUT=HERE/'recovery'
class Recover(OneIntervention):
    def decide(self,ctx):
        from gkbench.algos.base import Decision
        from GakumasCLI.native.native_session import NativeUnsupported
        from baseline import public_fallback
        tick=time.process_time()
        legal=list(map(tuple,ctx.obs['legal']))
        best=public_fallback(ctx.obs)
        original=ctx.record_incumbent
        def capture(action):
            nonlocal best
            if time.monotonic()<ctx.deadline:
                best=tuple(action)
                original(best)
        was_intervention=self.armed and len(legal)>1
        old_bank=self.fan.bank
        try:
            ctx.record_incumbent=capture
            return super().decide(ctx)
        except NativeUnsupported as exc:
            if TOKEN not in str(exc):raise
            if was_intervention:self.complete=True;self.armed=False
            if best not in legal:raise ValueError('Illegal previously registered incumbent')
            # Stock search updates its bank only after the entire action comparison.
            self.fan.bank=old_bank
            return Decision(best,dict(native_recovery=str(exc),step_index=ctx.obs['i'],
                            score_at_exception=ctx.obs['exam'].get('score'),legal_count=len(legal),
                            initial_credit=old_bank,final_credit=old_bank,intervention_failed=was_intervention,
                            policy_cpu_seconds=time.process_time()-tick))
        finally:
            ctx.record_incumbent=original

def scorer(channel,arm,threads):
    runner.MeteredBaseline=lambda threads:Recover(arm,threads)
    trial.ORIGINAL_SCORER(channel,arm,threads)

def one(arm):
    q=next(q for q in read(PANEL)['questions'] if q['id']==QID)
    runner.PLAN=PANEL;runner.DIGEST=PANEL_SHA;runner.scorer=scorer
    return runner.play((q,SLOT,arm,'wall',2,OUTPUT/'receipts'))

if __name__=='__main__':
    trial.freeze()
    OUTPUT.mkdir(exist_ok=True)
    manifest=dict(arm_logic=runner.sha(HERE/'recover.py'),frozen_study=runner.sha(HERE/'freeze.json'),
                  question=QID,deal=SLOT,
                  reason='Stock FanBudget native greedy continuation raised NativeUnsupported on a simulated card enchant. A repeat with the same natural seed reproduced it. Original receipt directory stays untouched.',
                  sensitivity='Catch only the recorded enchant exception, use latest timely legal public incumbent (runner legal fallback if none), retain entering bank.')
    target=OUTPUT/'freeze.json'
    if not target.exists():runner.write(target,manifest)
    if read(target)!=manifest:raise ValueError('Different recovery code')
    with ProcessPoolExecutor(2,mp_context=mp.get_context('spawn')) as pool:
        jobs=[a for a in ARMS if not(OUTPUT/'receipts/wall'/a/QID/f'{SLOT}.json').exists()]
        for f in as_completed([pool.submit(one,a) for a in jobs]):
            print(f.result()[0],flush=True)
