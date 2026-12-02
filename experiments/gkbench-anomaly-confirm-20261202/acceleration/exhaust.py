"""Independently enumerate all vote-count histories, score ties, and continuations."""
from itertools import combinations_with_replacement, product
from functools import lru_cache
from pathlib import Path
import json
from votes import NominationVotes

HERE = Path(__file__).resolve().parent

@lru_cache(None)
def counts(n, total):
    return [tuple(combination.count(i) for i in range(n))
            for combination in combinations_with_replacement(range(n+1),total)]

def reference(counts, scores):
    eligible = [i for i, v in enumerate(counts)
                if v >= 2 and (v >= 4 or scores[i] >= -.15)]
    return max(eligible,key=lambda i:(counts[i],scores[i]),default=None)

def main():
    cases = prefixes = checked_completions = 0
    found_early = 0
    for n in range(1,5):
        for scores in product((-.3,-.16,-.15,.05),repeat=n):
            candidates = tuple(range(n))
            predicted = dict(enumerate(scores))
            predicted['menu'] = 0.
            ballot = NominationVotes(candidates,predicted,['menu'])
            for seen in (0,2,4,6):
                remaining = 6-seen
                for prefix in counts(n,seen):
                    ballot.votes.clear()
                    ballot.votes.update(dict(enumerate(prefix)))
                    certain, winner = ballot.outcome(remaining)
                    answers = {reference(tuple(a+b for a,b in zip(prefix,suffix)),scores)
                               for suffix in counts(n,remaining)}
                    assert certain == (len(answers)==1),(scores,prefix,answers)
                    assert not certain or answers=={winner},(scores,prefix,winner,answers)
                    prefixes += 1
                    checked_completions += len(counts(n,remaining))
                    found_early += int(certain and remaining>0)
            cases += 1
    out=dict(score_profiles=cases,prefix_histograms=prefixes,completions=checked_completions,
             certified_before_six=found_early,errors=0)
    (HERE/'exhaustive.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)

if __name__=='__main__':main()
