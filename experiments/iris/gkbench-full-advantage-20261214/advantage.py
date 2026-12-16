"""Frozen public advantage models, exported as JSON. Inference requires no sklearn."""
import math
def score(m,x):
    z=(max(-4.,min(4.,(x[f]-m['mean'][f])/m['sd'][f]))*v for f,v in m['coef'].items())
    ridge=m['intercept']+math.fsum(z)
    if not m.get('trees'):return ridge
    def leaf(tree):
        j=0
        while tree[j][0] is not None:
            key,t,l,r=tree[j]
            j=l if x[key]<=t else r
        return tree[j][1]
    return ridge+m['scale']*math.fsum(leaf(t) for t in m['trees'])
