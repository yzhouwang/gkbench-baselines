"""Share a terminal rollout only after identical realized actions on the same scoring world."""
from collections import Counter
from conditional import FOLLOWUPS, Cursor, battle_view, check, public_action, view

def score_world(world, observation, plans, policy, cache, stats, deadline=None):
    memo={}
    scores=[]
    for plan in plans:
        b=battle_view(world.clone(),observation)
        cursor=Cursor(plan,observation)
        b.step(plan.root)
        prefix=[plan.root]
        for _ in range(FOLLOWUPS):
            if b.finished:break
            check(deadline)
            obs=view(b)
            action=cursor.next(obs,stats)
            if action is None:action=public_action(obs,policy,cache,stats)
            b.step(action)
            prefix.append(action)
        # At this point the two-decision option has expired. Equal actual actions on a
        # shared deterministic scoring world imply the same simulator and policy state.
        key=tuple(prefix)
        if key in memo:
            score,skipped=memo[key]
            stats['reused_tails']+=1
            stats['avoided_steps']+=skipped
        else:
            rest=0
            while not b.finished:
                check(deadline)
                b.step(public_action(view(b),policy,cache,stats))
                rest+=1
                if rest>1024:raise RuntimeError('nonterminating tail')
            score=b.score
            memo[key]=(score,rest)
        scores.append(score)
    return scores
