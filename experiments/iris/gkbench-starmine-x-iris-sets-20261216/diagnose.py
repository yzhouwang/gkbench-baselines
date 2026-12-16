"""Exercise the unchanged Iris adapter on public practice seeds; no hosted client."""
import sys, time, traceback, types
from hosted import HERE, QUESTIONS, read, Iris, play_episode, Counter
q=sys.argv[1]
model=Iris()
model.prepare()
original=model.decide
def traced(ctx):
    try: return original(ctx)
    except Exception:
        print('failed at', ctx.obs['exam']['turn'], 'batch', model.actor.phase.early.burst.first, flush=True)
        traceback.print_exc()
        raise
model.decide=traced
for seed in map(int,sys.argv[2:]):
    ep=play_episode(dict(id=q,set='idolroad',family=q,loadout=read(QUESTIONS/(q+'.json'))),
                    dict(index=0,seed=seed,split='practice'),model,10,keep_obs=False)
    ev=model.actor.phase.early.events
    print(q, seed, ep['err'],len(ep['steps']),Counter((e.get('first_done'),e.get('first_full')) for e in ev if e.get('race')),flush=True)
