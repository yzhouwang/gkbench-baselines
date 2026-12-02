from unittest.mock import patch

from controllers import choose, consume_hint, replan, shortlist
from conditional import Cursor, Plan, Rule

RANK=[('play',0),('end',),('drink',1)]


def test_menu_ablation():
    for hint in (None, *RANK[:2]):
        assert shortlist(RANK,hint,'B') == shortlist(RANK,hint,'C') == RANK[:2]
    assert shortlist(RANK,RANK[2],'B')==[RANK[0],RANK[2]]
    assert shortlist(RANK,RANK[2],'C')==RANK[:2]


def test_forced_steps_consume_hint_horizon():
    obs={'exam':{'turn':1},'hand':[], 'legal':[('end',)]}
    rules=(Rule((),0,(),('end',)), Rule((('end',),),0,(),('end',)))
    cursor=Cursor(Plan(('end',),rules),obs)
    assert consume_hint(cursor,obs)[0]==('end',)
    assert consume_hint(cursor,obs)[0]==('end',)
    act,stats=consume_hint(cursor,obs)
    assert act is None and stats['expired']==1


def test_incomplete_block_preserves_last_comparable_pair():
    from conditional import Expired
    class Policy:
        def rank(self,obs): return RANK
        def act(self,obs): return RANK[0]
    class World:
        def clone(self): return self
    obs={'legal':RANK}
    with (patch('controllers.canonical_world',return_value=World()),
          patch('controllers.decision_seed',return_value=3),
          patch('controllers.world_stream',side_effect=lambda *args: iter(range(4))),
          patch('controllers.many',side_effect=[[[2,2],[4,4]],Expired()])):
        result,meta=replan(obs,World(),None,"B",Policy(),4,10)
    assert result==('end',)
    assert meta['cutoff'] == 1 and meta['completed_worlds'] == 2


def test_matched_worlds_ties_and_order():
    class Policy:
        def rank(self,obs): return RANK
        def act(self,obs): return RANK[0]
    class World:
        def clone(self): return self
    seen=[]
    def terminal(worlds,obs,plans,*args,**kwargs):
        seen.append(worlds)
        return [[10]*len(worlds) for p in plans]
    with (patch('controllers.canonical_world',return_value=World()),
          patch('controllers.decision_seed',return_value=3),
          patch('controllers.world_stream',side_effect=lambda *args:iter(range(4))),
          patch('controllers.many',side_effect=terminal)):
        ret=choose({'legal':RANK},World(),RANK[2],order=('C','B'),policy=Policy())
    assert seen==[[0,1],[2,3],[0,1],[2,3]]
    assert ret['actions']=={'A':RANK[2],'B':RANK[0],'C':RANK[0]}


if __name__ == '__main__':
    tests = [test_menu_ablation, test_forced_steps_consume_hint_horizon,
             test_incomplete_block_preserves_last_comparable_pair, test_matched_worlds_ties_and_order]
    for test in tests:
        test()
    print(f'{len(tests)} controller checks passed')
