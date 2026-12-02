"""Open-loop semantic preferences following the same root as the frozen conditional option."""
from collections import Counter
from conditional import FOLLOWUPS, battle_view, intent, public_action, view

class FixedCursor:
    def __init__(self, plan, obs):
        self.rules=plan.rules
        self.history=()
        self.start=obs['exam']['turn']
        self.closed=False

    def move(self,obs):
        if self.closed:
            return None
        delta=obs['exam']['turn']-self.start
        votes=Counter(r.move for r in self.rules if r.history==self.history and r.turn_delta==delta)
        if votes:
            best=min(votes,key=lambda a:(-votes[a],a))
            for act in map(tuple,obs['legal']):
                if intent(obs,act)==best:
                    self.history+=(best,)
                    return act
        self.closed=True
        return None

def fixed_return(world, obs, plan, policy, cache):
    b=battle_view(world.clone(),obs)
    cursor=FixedCursor(plan,obs)
    b.step(plan.root)
    stats=Counter()
    depth=0
    while not b.finished:
        doc=view(b)
        a=cursor.move(doc) if depth<FOLLOWUPS else None
        if a is None:
            a=public_action(doc,policy,cache,stats)
        else:
            stats['fixed_hits']+=1
        b.step(a)
        depth+=1
        if depth>=1024: raise ValueError('nonterminating public continuation')
    return int(b.score)
