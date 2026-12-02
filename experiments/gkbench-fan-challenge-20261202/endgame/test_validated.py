from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

import validated_guarded as policy

FAN = ('play',0)
PROPOSED = ('play',1)

class Context:
    def __init__(self):
        self.obs={'legal':[FAN,PROPOSED],'exam':{'turn':3,'limit':5}}
        self.deadline=time.monotonic()+10
        self.calls=0
        self.recorded=[]

    def worlds(self,n):
        assert n==1
        self.calls+=1
        return [SimpleNamespace(clone=lambda: object())]

    def record_incumbent(self,action):
        self.recorded.append(action)


class TestPublicValidation(unittest.TestCase):
    def run_arm(self, public_scores, *, proposal=(10.,20.), complete=True, expire=False):
        ctx=Context()
        arm=object.__new__(policy.Challenger)
        arm.threads=1
        arm.net=None
        base=policy.Decision(FAN,{'ordinary':1})
        calls=[]
        def score(roots_ctx,legal,threads,deadline,**kwargs):
            calls.append(('discover',kwargs['worlds']))
            self.assertEqual(legal,[FAN,PROPOSED])
            vals={FAN:[proposal[0]]*16,PROPOSED:[proposal[1]]*16}
            return (vals if complete else {FAN:vals[FAN]}),{'native_searches':3}
        def sample(world,obs,domain,count):
            calls.append(('verify',count))
            return range(count)
        def evaluate(worlds,obs,plans,controller,stats,deadline):
            self.assertEqual([plan.root for plan in plans],[FAN,PROPOSED])
            self.assertEqual(controller.mode,'old')
            if expire: raise policy.Expired()
            return [[s]*len(worlds) for s in public_scores]
        with patch.object(policy.FanBudget,'decide',return_value=base), \
             patch.object(policy,'canonical_world',side_effect=lambda w,s:w), \
             patch.object(policy,'fan_root_vectors',side_effect=score), \
             patch.object(policy,'world_stream',side_effect=sample), \
             patch.object(policy,'many',side_effect=evaluate):
            result=arm.decide(ctx)
        return result,calls

    def test_requires_agreement_on_fresh_public_worlds(self):
        result,calls=self.run_arm([100,80])
        self.assertEqual(calls,[('discover',16),('verify',16)])
        self.assertEqual(result.action,FAN)
        result,_=self.run_arm([100,110])
        self.assertEqual(result.action,PROPOSED)

    def test_equal_public_score_keeps_baseline(self):
        self.assertEqual(self.run_arm([100,100])[0].action,FAN)

    def test_incomplete_or_unchanged_discovery_keeps_baseline(self):
        for arg in [{'complete':False},{'proposal':(20.,10.)}]:
            result,calls=self.run_arm([100,110],**arg)
            self.assertEqual(calls,[('discover',16)])
            self.assertEqual(result.action,FAN)

    def test_expired_public_validation_keeps_baseline(self):
        self.assertEqual(self.run_arm([100,110],expire=True)[0].action,FAN)
