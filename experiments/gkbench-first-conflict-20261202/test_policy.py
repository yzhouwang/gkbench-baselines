"""Exact regression cases for the bounded change to the published FanBudget backup."""
from collections import Counter
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import policy
from policy import BaseFan, FirstConflictFan, BackupSearch
from ghl_fan_budget import Line, load_weights

A, B, C = [('play', i) for i in range(3)]
X, Y = [('play', i) for i in (3, 4)]


class Game:
    def __init__(self, graph, hidden, signal=None, prefix=()):
        self.graph = graph
        self.hidden = hidden
        self.prefix = prefix
        self.signal = signal or {}

    @property
    def finished(self):
        return isinstance(self.graph[self.prefix], tuple)

    @property
    def state(self):
        return self

    @property
    def score(self):
        return self.graph[self.prefix][self.hidden]

    def clone(self):
        return Game(self.graph, self.hidden, self.signal, self.prefix)

    def step(self, action, observe=False):
        assert action in self.graph[self.prefix]
        self.prefix += (action,)

    def oracle(self):
        if self.finished:
            return (), self.score
        choices = []
        for action in sorted(self.graph[self.prefix]):
            child = self.clone()
            child.step(action)
            path, value = child.oracle()
            choices.append(((action,)+path, value))
        return max(choices, key=lambda pair: pair[1])


class ToySearch(BackupSearch):
    def __init__(self):
        self.stats = Counter()
        self.deadline = None

    def screen(self, line):
        s = line.session
        return s.prefix, s.signal.get((s.prefix, s.hidden))

    def complete(self, lines):
        for line in lines:
            line.path, line.score = line.session.oracle()


def compare(graph, count=2, signal=None):
    rows = []
    for repair in (False, True):
        search = ToySearch()
        lines = [Line(Game(graph, w, signal), w) for w in range(count)]
        search.complete(lines)
        result, shadow = [None]*count, [None]*count
        search.first(lines, result, shadow, repair)
        rows.append((result, shadow, search.stats))
    assert rows[0][0] == rows[1][1]
    return rows[0][0], rows[1][0], rows[1][2]


class SearchRegression(unittest.TestCase):
    def test_hidden_guess_reverses_first_conflict(self):
        graph = {(): [A, B], (A,): [X, Y], (A, X): (100, 0), (A, Y): (0, 100), (B,): (80, 110)}
        base, new, stats = compare(graph)
        self.assertEqual((base, new), ([100, 0], [80, 110]))
        self.assertEqual((stats['first_conflicts'], stats['first_flips'], stats['first_strict_flips']), (1, 1, 1))

    def test_public_revelation_makes_the_guess_executable(self):
        graph = {(): [A, B], (A,): [X, Y], (A, X): (100, 0), (A, Y): (0, 100), (B,): (80, 110)}
        base, new, stats = compare(graph, signal={((A,), 0): 'white', ((A,), 1): 'black'})
        self.assertEqual((base, new, stats['first_flips']), ([100, 100], [100, 100], 0))

    def test_unvoted_safe_third_action_remains_unavailable(self):
        graph = {(): [A, B, C], (A,): (100, 0), (B,): (0, 100), (C,): (90, 90)}
        base, new, stats = compare(graph)
        self.assertEqual((sum(base), sum(new), stats['completed_first_comparisons']), (100, 100, 1))

    def test_tie_prefers_canonical_action_and_is_counted_separately(self):
        graph = {(): [A, B], (A,): (80, 20), (B,): [X, Y], (B, X): (70, 0), (B, Y): (0, 100)}
        base, new, stats = compare(graph)
        self.assertEqual((base, new, stats['first_flips'], stats['first_strict_flips']), ([0, 100], [80, 20], 1, 0))

    def test_disjoint_histories_retain_separate_first_disagreements(self):
        graph = {(): [X], (X,): [Y], (X, Y): [A, B], (X, Y, A): (70, 50, 100, 0), (X, Y, B): (0, 100, 20, 70)}
        signals = {((X,), w):w//2 for w in range(4)}
        base, new, stats = compare(graph, count=4, signal=signals)
        self.assertEqual((base, new), ([70, 50, 100, 0], [70, 50, 100, 0]))
        self.assertEqual(stats['first_conflicts'], 2)

    def test_only_the_first_disagreement_changes_order(self):
        # In the first two worlds A leads to the exact hidden-guess counterexample.
        # A third world votes B, so that first conflict consumes the correction.
        graph = {(): [A, B], (A,): [X, Y], (A, X): [A, B], (A, X, A): (100, 0, 0),
                 (A, X, B): (0, 100, 0), (A, Y): (80, 110, 0), (B,): (10, 10, 20)}
        base, new, stats = compare(graph, count=3)
        self.assertEqual((base, new), ([100, 0, 0], [100, 0, 0]))
        self.assertEqual(stats['first_conflicts'], 1)
        self.assertGreater(stats['conflicting_decisions'], 1)


class FallbackRegression(unittest.TestCase):
    def invoke(self, klass, probs, fake_batch):
        algo = klass.__new__(klass)
        algo.threads = 1
        algo.bank = 0
        algo.weights = load_weights('log_mean')
        algo.propose = lambda obs, legal: ([A,B], dict(zip((A,B), probs)))
        recorded = []
        ctx = SimpleNamespace(obs={'legal': [A,B]}, worlds=lambda n: [object()], record_incumbent=recorded.append)
        with patch.object(policy, 'run_batch', side_effect=fake_batch):
            decision = algo.decide(ctx)
        return decision, recorded

    def test_incomplete_two_root_batch_preserves_public_nomination(self):
        def fake(world, legal, roots, threads, deadline, count, seed, repair, record):
            vals = {B: (100,)*count}
            record(vals)
            return vals, vals, Counter(cutoff=1)
        for klass in (BaseFan, FirstConflictFan):
            d, votes = self.invoke(klass, (.55, .45), fake)
            self.assertEqual((d.action, votes, d.meta['world_actions'], d.meta['completed_root_batches']), (A, [A], 32, 0))
            self.assertFalse(d.meta['shadow_comparable'])

    def test_partial_screen_batch_preserves_last_complete_incumbent(self):
        calls = []
        def fake(world, legal, roots, threads, deadline, count, seed, repair, record):
            calls.append(count)
            vals = {A: (1,)*count, B: (3,)*count} if len(calls)==1 else {A: (100,)*count}
            record(vals)
            return vals, vals, Counter(cutoff=int(len(calls)==2))
        for klass in (BaseFan, FirstConflictFan):
            calls.clear()
            d, votes = self.invoke(klass, (.99, .01), fake)
            self.assertEqual((d.action, votes, calls, d.meta['completed_root_batches']), (B, [A,B], [4,4], 1))
            self.assertFalse(d.meta['shadow_comparable'])

    def test_forced_move_has_no_sampling_or_debit(self):
        for klass in (BaseFan, FirstConflictFan):
            algo = klass.__new__(klass)
            algo.bank = 23
            d = algo.decide(SimpleNamespace(obs={'legal':[A]}))
            self.assertEqual((d.action, d.meta['world_actions'], algo.bank), (A, 0, 23))


if __name__ == '__main__':
    unittest.main()
