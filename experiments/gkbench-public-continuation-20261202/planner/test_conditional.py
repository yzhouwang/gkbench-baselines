"""Exact public-combo game. The visible draw identifies which payoff to take; hand slots move."""
from collections import Counter
import unittest
from unittest.mock import patch

import conditional as c


def card(name):
    return dict(id=name,u=0,p=1)


class Game:
    def __init__(self,signal,novel=False):
        self.signal=signal
        self.novel=novel
        self.stage=0
        self.score=0

    def clone(self):
        t=Game(self.signal,self.novel)
        t.stage,t.score=self.stage,self.score
        return t

    @property
    def finished(self):
        return self.stage==2

    def obs(self):
        if self.stage==0:
            names=['six','prepare']
        else:
            names=['wait',self.signal] if self.novel else [self.signal,'wait']
            if self.novel:
                names.append('unused')
        return dict(hand=[card(n) for n in names],legal=[['play',i] for i in range(len(names))],
                    drinks=[],exam={'turn':self.stage+1},i=self.stage,played=[])

    def step(self,action):
        name=self.obs()['hand'][action[1]]['id']
        if self.stage==0 and name=='prepare':
            self.stage=1
            return
        self.score=6 if self.stage==0 else (10 if name==self.signal else 1)
        self.stage=2


class PublicTail:
    def rank(self,obs):
        return list(map(tuple,obs['legal']))

    def act(self,obs):
        for a in self.rank(obs):
            if obs['hand'][a[1]]['id']=='wait':return a
        return self.rank(obs)[0]


def expert(w,seed,stats):
    if w.stage==0:
        return (('play',1),('play',0))
    return (('play',0),)


class PublicPlanTest(unittest.TestCase):
    def test_setup_redeems_on_two_distinct_new_hands_with_swapped_slots(self):
        q=PublicTail();obs=Game('red').obs();stats=Counter()
        # Oracle used only to propose two public response rules on the development half.
        with patch.object(c,'battle_view',lambda w,o:w),patch.object(c,'view',lambda w:w.obs()), \
             patch.object(c,'world_stream',return_value=[Game('red'),Game('blue'),Game('blue')]), \
             patch.object(c,'proposal_route',side_effect=expert):
            shelf=c.propose(None,obs,q)
            option=next(p for p in shelf if p.root==('play',1))
            for color in ['red','blue']:
                novel=Game(color,novel=True)
                self.assertEqual(c.rollout(novel,obs,shelf[0],q),6)
                self.assertEqual(c.rollout(novel,obs,c.Plain(option.root),q),1)
                self.assertEqual(c.rollout(novel,obs,option,q,stats=stats),10)
            self.assertEqual((stats['unseen_hand_hits'],stats['post_draw_hits']),(2,2))
            self.assertEqual(c.rollout(Game('green',novel=True),obs,option,q,stats=stats),1)
            self.assertEqual(stats['option_fallbacks'],1)

    def test_turn_guard_and_card_identity_include_upgrades(self):
        original=Game('red').obs()
        child=Game('red',True);child.step(('play',1))
        o=child.obs()
        rule=c.Rule((),1,c.hand(o),c.intent(o,('play',1)))
        p=c.Plan(('play',1),(rule,))
        o['hand'][1]['u']=1
        self.assertIsNone(c.Cursor(p,original).next(o,Counter()))
        o['hand'][1]['u']=0
        o['exam']['turn']=4
        self.assertIsNone(c.Cursor(p,original).next(o,Counter()))

if __name__=='__main__':unittest.main()
