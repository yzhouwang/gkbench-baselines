"""Public UI policy and terminal-return heads fitted on paired executable continuations."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0, str(WORK/'gkbench-baselines-release/algorithms'))
sys.path.insert(0, str(WORK/'gkbench-p4-20261201/reveal'))
from ghl_uinet_prior import PublicPolicy as FrozenPrior
from options import _spec, card_features

WEIGHTS = HERE/'weights.json'


def card_attrs(obs, action):
    if action[0] != 'play':
        return np.zeros(4)
    card = card_features(_spec(obs['hand'][action[1]]))
    return np.array([np.log1p(card.immediate)/3, card.payoff/5, card.setup/5, card.extra/4])


def phase(obs):
    e = obs['exam']
    return (e['turn']-1) / max(1, e['limit']-1)


def action_features(obs, legal, logits, teacher_adv):
    progress = phase(obs)
    plan = obs['exam'].get('plan', 0)
    strength = sum(np.log1p(max(0, v)) for _, v, _ in obs.get('status', []))/15
    centered = np.clip(logits - logits.max(), -12, 0)/3
    adv = np.clip(teacher_adv-np.mean(teacher_adv), -3, 3)
    rows = []
    for a,l,g in zip(legal,centered,adv):
        c = card_attrs(obs, a)
        core = np.r_[[float(a[0]==k) for k in ('play','drink','end')], c, l, g]
        rows.append(np.r_[core, core*progress, core*(1-progress)*strength,
                          core*(plan==1),core*(plan==2),core*(plan==3)])
    arr = np.asarray(rows)
    return arr-arr.mean(axis=0)


def value_features(obs, original_median):
    n=obs['num']
    return np.array([1., original_median-12., np.log1p(max(0,n['score']))/10., phase(obs),
                     n['stamina']/max(1,n['max_stamina']), len(obs['deck'])/20,
                     len(obs['drinks'])/4, *(float(obs['exam']['plan']==i) for i in (1,2,3))])


class PublicPolicy:
    """act and rank take only the public UI document; action slots are resolved anew each call."""
    def __init__(self, mode='old', threads=1):
        if mode not in ('old', 'new'):
            raise ValueError(mode)
        self.mode=mode
        self.prior=FrozenPrior(threads=threads)
        self.model=None
        if mode=='new':
            self.load()

    def load(self):
        if self.model is None:
            data=json.loads(WEIGHTS.read_bytes())
            self.model={**data,'action_coef':np.array(data['action_coef']), 'value_coef':np.array(data['value_coef'])}
        return self.model

    def heads(self,obs):
        inputs=self.prior.policy.encode(obs,self.prior.policy.f)
        feed={k:inputs[k] for k in self.prior.policy.inputs}
        logits,adv,value=self.prior.policy.sess.run(['logit','adv','value'],feed,self.prior.run_options)
        n=len(obs['legal'])
        return logits[0,:n].astype(float),adv[0,:n].astype(float),float(value[0,2])+13.

    def rank(self,obs):
        legal=list(map(tuple,obs['legal']))
        if len(legal)==1:
            return legal
        if self.mode=='old':
            scores=self.prior.probabilities(obs)
        else:
            logits,adv,_=self.heads(obs)
            features=action_features(obs,legal,logits,adv)
            model=self.load()
            scores=features @ model['action_coef'] + model['prior_strength']*(logits-logits.max())
        return [legal[i] for i in sorted(range(len(legal)),key=lambda i:-scores[i])]

    def act(self,obs):
        return self.rank(obs)[0]

    def advantages(self,obs):
        """Predicted paired log-return difference from taking the old policy's preferred root."""
        logits,adv,_=self.heads(obs)
        legal=list(map(tuple,obs['legal']))
        raw=action_features(obs,legal,logits,adv) @ self.load()['action_coef']
        return dict(zip(legal,(raw-raw[np.argmax(logits)]).tolist()))

    def value(self,obs):
        _,_,median=self.heads(obs)
        model=self.load()
        return float(median+value_features(obs,median) @ model['value_coef'])
