import math
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from challenger import BudgetReached, Endgame

SAFE, SETUP = ('play', 0), ('play', 1)
LEFT, RIGHT = ('play', 0), ('play', 1)


class Game:
    def __init__(self, bit, branch='root', score=0, *, reveal=False, outside=95):
        self.bit, self.branch = bit, branch
        self.state = SimpleNamespace(score=score)
        self.finished = branch == 'terminal'
        self.reveal, self.outside = reveal, outside

    def clone(self):
        return Game(self.bit,self.branch,self.state.score,reveal=self.reveal,outside=self.outside)

    def legal_actions(self):
        return (LEFT, RIGHT)

    def step(self, action, *, observe):
        if self.branch == 'root' and action == SETUP:
            self.branch = 'guess'
        else:
            self.state.score = self.outside if self.branch == 'root' else 100 * (self.bit == action[1])
            self.branch = 'terminal'
            self.finished = True


def signal(session):
    return (session.branch, session.bit if session.reveal else None)


@patch('challenger.public_screen', signal)
class EndgameTests(TestCase):
    def test_public_score_and_clairvoyant_upper(self):
        search=Endgame(math.inf, 1000)
        sessions=[(i,Game(i)) for i in range(2)]
        feasible,upper,_=search.value(sessions,SETUP)
        self.assertEqual(sorted(feasible.values()), [0,100])
        self.assertEqual(sorted(upper.values()), [100,100])

    def test_robust_gate_can_keep_lower_public_score(self):
        search=Endgame(math.inf, 1000)
        states=[Game(i) for i in range(2)]
        ans, _, gap=search.solve(states,[SAFE,SETUP],SETUP,None)
        self.assertEqual((ans,gap),(SETUP,0))
        ans, _, gap=search.solve(states,[SAFE,SETUP],SAFE,None)
        self.assertEqual((ans,gap),(SAFE,0))

    def test_public_reveal_cashout(self):
        search=Endgame(math.inf, 1000)
        states=[Game(i,reveal=True) for i in range(2)]
        action,plan,gain=search.solve(states,[SAFE,SETUP],SAFE,None)
        self.assertEqual((action,gain),(SETUP,10))
        self.assertEqual(plan,{('guess',0):LEFT,('guess',1):RIGHT})

    def test_enforced_budget(self):
        with self.assertRaises(BudgetReached):
            Endgame(math.inf,1).solve([Game(0),Game(1)],[SAFE,SETUP],SAFE,None)
