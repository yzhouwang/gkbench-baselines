"""Certify the frozen six-world nomination using pairs in the original world order."""
from collections import Counter


class NominationVotes:
    def __init__(self, outside, predicted, menu):
        best_menu = max(predicted[a] for a in menu)
        self.outside = tuple(outside)
        self.minimum = {a: 2 if predicted[a] >= best_menu - .15 else 4 for a in outside}
        # Python max keeps the earliest eligible action when both ranking keys tie.
        self.priority = {a: (predicted[a], -index) for index, a in enumerate(outside)}
        self.votes = Counter()

    def update(self, actions):
        self.votes.update(actions)

    def outcome(self, remaining):
        """Return (certain, winner); None is the frozen proposer's no-nomination outcome."""
        eligible = [a for a in self.outside if self.votes[a] >= self.minimum[a]]
        winner = max(eligible, key=lambda a: (self.votes[a], self.priority[a]), default=None)
        for a in self.outside:
            if a == winner:
                continue
            upper = self.votes[a] + remaining
            if upper < self.minimum[a]:
                continue
            if winner is None or (upper, self.priority[a]) > (self.votes[winner], self.priority[winner]):
                return False, None
        return True, winner


def paired_nominee(routes, search, outside, predicted, menu):
    """Complete precisely the prefix needed; route.world retains its original native seed."""
    if len(routes) != 6:
        raise ValueError("Expected the frozen six-world ballot")
    ballot = NominationVotes(outside, predicted, menu)
    for start in range(0, 6, 2):
        pair = routes[start:start+2]
        search.complete(pair)
        ballot.update(tuple(line.path[0]) for line in pair if line.path)
        used = start + len(pair)
        certain, winner = ballot.outcome(6-used)
        if certain:
            return winner, used
    raise AssertionError("Completed ballot must be determined")
