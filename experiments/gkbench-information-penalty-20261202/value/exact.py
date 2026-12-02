"""Enumerate ordered physical cards, preserving multiplicities, with rational arithmetic."""
from fractions import Fraction as F
from itertools import permutations,product
from math import factorial
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent

def charge(order,k):
    return sum(order[:k])-F(k,len(order))*sum(order)
def avg(xs):
    xs=list(xs)
    return sum(xs,F(0))/len(xs)

def main():
    tests=0
    # All pools, including duplicates and unequal draws. All counts are pre-measurable.
    for n in range(1,7):
        for stock in [tuple(range(n)),tuple(i%3 for i in range(n)),tuple([-5,1,2,9,1,3][:n])]:
            for k in range(n+1):
                vals=[charge(o,k) for o in permutations(stock)]
                assert sum(vals)==0;tests+=1
    # An adaptive public player may choose a different k and a different stock given a prior public reveal.
    paths=[]
    for first,second in product(permutations((0,1,3)),permutations((2,7,11))):
        k=1 if first[0]>0 else 2
        p1=charge(first,1);p2=charge(second,k)
        paths.append((p1,p2))
    assert avg(p+q for p,q in paths)==0
    # Choosing k after seeing the shuffled card is an oracle selection and violates that guarantee.
    wrong=avg(max(charge(order,1),charge(order,2)) for order in permutations((0,1,3)))
    assert wrong>0
    # Distinct profitable public card combos must survive legitimate reveals.
    # For a hidden guess, price the earned reward surprise. With the bit public the reward is deterministic.
    oracle_hidden=avg(max((100 if action==w else 0) for action in (0,1)) for w in (0,1))
    def guess(w,a,revealed):
        reward=100 if w==a else 0
        expected=reward if revealed else 50
        return reward-(reward-expected)
    hidden=avg(max(guess(w,a,False) for a in (0,1)) for w in (0,1))
    revealed=avg(max(guess(w,a,True) for a in (0,1)) for w in (0,1))
    safe=avg(r-(r-95) for r in (80,110))
    assert (oracle_hidden,hidden,safe,revealed)==(100,50,95,100)
    # Revealed hand is a partial basis: adding a zero hand value cannot repair a hidden payoff unrelated to the recycle.
    out=dict(uniform_pool_tests=tests,adaptive_second_draw_mean=float(avg(p+q for p,q in paths)),late_k_bias=float(wrong),
             hidden_raw=float(oracle_hidden),hidden_corrected=float(hidden),public_safe=float(safe),visible_corrected=float(revealed),
             scope="Bit example uses its exact reward potential; it tests sign/observation semantics, not the learned Gakumas weights.")
    (HERE/'exact.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
if __name__=='__main__':main()
