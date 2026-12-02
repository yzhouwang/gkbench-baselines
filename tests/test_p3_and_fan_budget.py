"""Deterministic tests for Public-History P3 and FanBudget.

They need the GKBench SDK on the path (``gkbench``); FanBudget tests also need numpy and onnxruntime,
which ``ghl_uinet_prior`` imports. No native engine, UINet model or referee is used: the search is
replaced by deterministic stand-ins. Run with::

    python -m unittest tests/test_p3_and_fan_budget.py
"""
from collections import Counter
from pathlib import Path
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "algorithms"))

from ghl_public_history_p3 import Line, Search  # noqa: E402

try:
    import ghl_fan_budget  # noqa: E402
    from ghl_fan_budget import FanBudget, make_worlds  # noqa: E402
    HAVE_FAN = True
except ImportError:  # numpy / onnxruntime missing
    HAVE_FAN = False

WAIT, LEFT, RIGHT = ("end",), ("play", 0), ("play", 1)


class ToyWorld:
    def __init__(self, hidden, reveal=99, prefix=3):
        self.hidden, self.reveal, self.prefix = hidden, reveal, prefix
        self.depth = self.score = 0
        self.state = self

    @property
    def finished(self):
        return self.depth > self.prefix

    def clone(self):
        new = ToyWorld(self.hidden, self.reveal, self.prefix)
        new.depth, new.score = self.depth, self.score
        return new

    def step(self, action, observe=False):
        if self.depth < self.prefix:
            assert action == WAIT
        else:
            assert action in (LEFT, RIGHT)
            self.score = 10 if action == (LEFT, RIGHT)[self.hidden] else 0
        self.depth += 1

    def key(self):
        # The signal appears for one step and then disappears. A history-aware
        # policy can still use a signal it saw earlier.
        return self.depth, self.hidden if self.depth == self.reveal else None


class ToySearch(Search):
    def __init__(self):
        self.stats = Counter()

    def screen(self, line):
        return line.session.key()

    def complete(self, lines):
        for line in lines:
            s = line.session
            line.score = 10
            line.path = (WAIT,) * (s.prefix - s.depth) + ((LEFT, RIGHT)[s.hidden],)


class TestPublicHistory(unittest.TestCase):
    def simulate(self, reveal):
        search = ToySearch()
        lines = [Line(ToyWorld(i, reveal), i) for i in (0, 1)]
        search.complete(lines)
        return search.reconcile(lines), search.stats

    def test_still_identical_after_three_decisions(self):
        score, stats = self.simulate(reveal=99)
        self.assertEqual(score, 10)  # clairvoyant proposals sum to 20
        self.assertEqual(stats["conflicting_decisions"], 1)
        self.assertEqual(stats["max_shared_depth"], 4)

    def test_public_reveal_branches_then_distinct_histories_may_converge(self):
        score, stats = self.simulate(reveal=1)
        self.assertEqual(score, 20)
        self.assertEqual(stats["conflicting_decisions"], 0)


class FakeWorld:
    def clone(self):
        return self


class FakeDeck:
    def __init__(self, items):
        self.deck = items
        self.rng = SimpleNamespace(state=0)


class FakeCanonical:
    def __init__(self, items):
        self.deck = FakeDeck(items)

    def clone(self):
        child = FakeCanonical(list(self.deck.deck))
        child.deck.rng.state = self.deck.rng.state
        return child

    def edit(self, fn):
        fn(self)


@unittest.skipUnless(HAVE_FAN, "numpy / onnxruntime are needed to import ghl_fan_budget")
class TestFanBudget(unittest.TestCase):
    first, second, third = ("play", 1), ("play", 0), ("play", 2)

    def run_case(self, probs_map, scores_by_root, expected_choice, expected_alloc, bank=0):
        pol = FanBudget.__new__(FanBudget)
        pol.threads = 2
        pol.bank = bank
        pol.weights = ghl_fan_budget.load_weights(FanBudget.weight_key)
        pol.propose = lambda obs, legal: (
            sorted(probs_map, key=lambda a: (-probs_map[a], a))[:3],
            probs_map,
        )
        records = []
        ctx = SimpleNamespace(
            obs={"legal": sorted(probs_map)},
            worlds=lambda n: [FakeWorld()],
            record_incumbent=records.append,
        )

        def fake_vectors(context, roots, threads, deadline, *, worlds, seed, mode, log_inner, on_complete):
            self.assertEqual(mode, "reverse")
            self.assertEqual(worlds % 2, 0)
            vals = {}
            for key in sorted(roots):
                vals[key] = tuple(scores_by_root[key][:worlds])
                on_complete(vals)
            return vals, {"native_searches": len(roots) * worlds}

        with patch.object(ghl_fan_budget, "fan_root_vectors", fake_vectors):
            decision = pol.decide(ctx)
        self.assertEqual(decision.action, expected_choice)
        self.assertEqual(records[-1], expected_choice)
        self.assertEqual(decision.meta["allocation"], expected_alloc)
        return decision

    def test_ordinary_sixteen_worlds(self):
        probs = {self.first: 0.55, self.second: 0.45}
        d = self.run_case(probs, {self.first: [100] * 16, self.second: [200] * 16}, self.second, "ordinary")
        self.assertEqual((d.meta["sampled_worlds"], d.meta["final_credit"]), (16, 0))
        # Exact score tie: arithmetic breaks lexicographically.
        self.run_case(probs, {self.first: [200] * 16, self.second: [200] * 16}, self.second, "ordinary")
        self.run_case(probs, {self.first: [300] * 16, self.second: [200] * 16}, self.first, "ordinary")

    def test_low_entropy_early_stop_banks_sixteen_units(self):
        probs = {self.first: 0.96, self.second: 0.04}
        d = self.run_case(probs, {self.first: [300] * 8, self.second: [200] * 8}, self.first, "screen")
        self.assertEqual(d.meta["early_stop"], 1)
        self.assertEqual(d.meta["blocks"], 2)
        self.assertEqual(d.meta["world_actions"], 16)
        self.assertEqual(d.meta["final_credit"], 16)

    def test_low_entropy_without_agreement_runs_sixteen_worlds(self):
        probs = {self.first: 0.96, self.second: 0.04}
        for scores, expected in (
            ({self.first: [200] * 8, self.second: [200] * 8}, self.second),
            ({self.first: [100] * 8, self.second: [200] * 8}, self.second),
        ):
            d = self.run_case(probs, scores, expected, "screen")
            self.assertEqual(d.meta["early_stop"], 0)
            self.assertEqual(d.meta["blocks"], 3)
            self.assertEqual(d.meta["world_actions"], 32)
            self.assertEqual(d.meta["final_credit"], 0)

    def test_high_entropy_spends_bank_on_three_roots(self):
        probs = {self.first: 0.34, self.second: 0.33, self.third: 0.33}
        scores = {k: [1000 if k == self.third else 900] * 32 for k in probs}
        d = self.run_case(probs, scores, self.third, "expanded", bank=64)
        self.assertEqual(d.meta["sampled_worlds"], 32)
        self.assertEqual(d.meta["final_credit"], 0)

    def test_hosted_metadata(self):
        self.assertEqual(FanBudget.name, "ghl-fan-entropy-allocation")
        self.assertEqual(FanBudget.about["family"], "ghl-fan-entropy-allocation")
        self.assertIs(ghl_fan_budget.FanBudgetHosted, FanBudget)

    def test_reverse_worlds_are_paired_uniform_permutations(self):
        teacher_stub = ModuleType("uinet.teacher")
        teacher_stub.Teacher = lambda **kwargs: SimpleNamespace()
        with patch.dict(sys.modules, {"uinet": ModuleType("uinet"), "uinet.teacher": teacher_stub}):
            size, count = 12, 16
            worlds = make_worlds(FakeCanonical(list(range(size))), 12345, "reverse", count=count)
            with self.assertRaises(ValueError):
                make_worlds(FakeCanonical(list(range(4))), 1, "reverse", count=3)
        self.assertEqual([w.world for w in worlds], list(range(count)))
        for i in range(0, count, 2):
            plus, minus = (worlds[i].session.deck.deck, worlds[i + 1].session.deck.deck)
            self.assertEqual(sorted(plus), list(range(size)))
            self.assertEqual(sorted(minus), list(range(size)))
            self.assertEqual(plus[:4], minus[:4])  # shared next four draws
            self.assertEqual(plus[4:], minus[4:][::-1])  # reversed tail


if __name__ == "__main__":
    unittest.main()
