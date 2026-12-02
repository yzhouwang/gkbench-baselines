"""Public fixed-root price of a draw. Search computes differences within one recycled pool."""
from functools import lru_cache
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent


def scale_features(obs):
    ex=obs['exam']; num=obs['num']; limit=max(1,ex['limit']); turn=ex['turn']
    progress=(turn-1)/limit
    return [math.log1p(max(ex.get('permil') or [0])/1000), math.log1p(num['max_stamina']),
            math.log1p(len(obs['deck'])+len(obs['hand'])+len(obs.get('grave',()))),
            math.log1p(limit), float('FINAL' in (ex.get('step') or '')),
            float(ex.get('produce')=='tower'), progress,
            math.log1p(max(0,num['score']))*progress]


@lru_cache(maxsize=1)
def model():
    return json.loads((HERE/'model.json').read_bytes())


@lru_cache(maxsize=1)
def weights():
    return {(cid,int(u)):v for cid,tiers in model()['weights'].items() for u,v in tiers.items()}


def scale(obs):
    s=model()['scale']
    log_est=s['intercept']+sum(w*(v-m)/d for w,v,m,d in zip(s['coef'],scale_features(obs),s['mean'],s['std']))
    return max(1.,obs['num']['score'],math.expm1(min(16.,max(0.,log_est))))


def weights_for(obs):
    scale_points=scale(obs)
    return {card:value*scale_points for card,value in weights().items()}
