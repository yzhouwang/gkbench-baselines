"""Pure public gate. Inputs restricted to prior ranks/probabilities, competition and simulation statistics."""
import math,statistics
def inputs(e,code):
    j=e['proposal']
    v=e['scores8']
    p=e['prior'];w=e['first_width']
    assert 0<j<w and len(v)==8*w
    y=[math.log(max(100,x)) for x in v]
    ref=y[:8]
    raw=[b-a for a,b in zip(ref,y[8*j:8*j+8])]
    d=sorted(raw);m=statistics.fmean(d);sd=statistics.stdev(d)
    prior=min(16,math.log(max(1e-12,p[0])/max(p[j],1e-12)))
    a,b=e['root_moves'][0][0],e['root_moves'][j][0]
    vol=statistics.stdev(ref)
    # Domain features have bounded influence. No seed, question, screen or timing inputs.
    x={'margin':math.asinh(m/.03),'volatility':math.asinh(sd/.06),
       'min':math.asinh(d[0]/.12),'max':math.asinh(d[-1]/.12),
       'drop_best':math.asinh(statistics.fmean(d[:-1])/.03),
       'median':math.asinh(statistics.median(d)/.03),
       'support':sum(t>1e-7 for t in d)/8,'ties':sum(abs(t)<=1e-7 for t in d)/8,
       't':min(5.,max(-5.,m*math.sqrt(8)/(sd+.005))),
       'prior_gap':math.log1p(prior),'p0':p[0],'entropy':-sum(z*math.log(max(z,1e-15)) for z in p),
       'rank':j-1,'turns':e['tl']-4,'extra':math.log2(e['worlds']/8),
       'width':w,'ref_sd':math.asinh(vol/.1),
       'alt_drink':int(b=='drink'),'alt_end':int(b=='end'),
       'ref_drink':int(a=='drink'),'ref_end':int(a=='end'),
       'both_play':int(a==b=='play'),'strong_dispute':int(p[0]>.95)}
    # Partial pooling via plan-specific intercepts and a few interactions.
    for k in (2,3,4):
        x[f'is{k}']=int(k==code)
        for feat in ('prior_gap','margin','support','volatility','alt_drink','ref_drink','ref_sd'):
            x[f'{k}_{feat}']=x[feat]*int(k==code)
    return x
def predict(model,features):
    def z(name):
        return min(4.,max(-4.,(features[name]-model['mean'][name])/model['sd'][name]))
    return model['intercept']+math.fsum(z(k)*b for k,b in model['coef'].items())
