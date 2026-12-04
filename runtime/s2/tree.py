"""Refine sibling information sets only where their partition can affect S2.

For valid native sessions in a single round, the ordered card IDs in the hand,
turn and score are observable. Different values immediately separate histories.
Within one bucket, equal full states modulo the order of the draw pile and the
future RNG imply equal public projections. Ambiguous siblings still go through
the exact public renderer. Recorded plan keys keep the original renderer.
"""
from collections import defaultdict
import ctypes
from functools import lru_cache


@lru_cache(maxsize=1)
def search_class(parent):
    from .plan import PLAN_DEPTH
    from .screen import verified_layout
    from GakumasCLI.native import layout as layout
    from GakumasCLI.native.native_session import NativeExamSession
    if not verified_layout():
        return parent
    memcmp = ctypes.CDLL(None).memcmp
    memcmp.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    memcmp.restype = ctypes.c_int
    state = layout.GkmsState
    start_rng = state.rng.offset
    end_rng = start_rng + ctypes.sizeof(ctypes.c_uint32)
    start_pile = state.zone.offset
    after_pile = start_pile + ctypes.sizeof(state().zone[0])
    end_state = ctypes.sizeof(state)

    def interchangeable(left, right):
        # Both snapshots are kept alive by the rows in this local partition.
        # Compare every byte, including card instances and hidden fields, except
        # the future RNG and the separately checked deck-zone permutation.
        a, legal_a, deck_a = left
        b, legal_b, deck_b = right
        if legal_a != legal_b or deck_a != deck_b:
            return False
        addr_a, addr_b = ctypes.addressof(a), ctypes.addressof(b)
        return (memcmp(addr_a, addr_b, start_rng) == 0
                and memcmp(addr_a + end_rng, addr_b + end_rng, start_pile - end_rng) == 0
                and memcmp(addr_a + after_pile, addr_b + after_pile, end_state - after_pile) == 0)

    class PartitionSearch(parent):
        _sibling_refinement = True

        def _partition(self, lines, plan):
            keys, buckets = {}, defaultdict(list)
            for line in lines:
                s = line.session
                state = s._export()
                if state.s_finished:
                    continue
                hand = tuple(state.cards[i].produce_card_id for i in state.zone[1][:state.zone_n[1]])
                # The caller checked that all worlds share the same round and config.
                # Resolve IDs via the same string table as the original UI renderer.
                key = state.s_turn, state.st.score, tuple(s._round.ctx.s(i) for i in hand)
                buckets[key].append(line)
            canonical = super().screen
            for rows in buckets.values():
                whole = plan is not None and len(rows) == len(lines) and len(plan) < PLAN_DEPTH
                if len(rows) == 1 or (not whole and all(x.path == rows[0].path for x in rows[1:])):
                    # This whole bucket settles at the same per-world scores under
                    # every possible refinement, and the stock planner records no
                    # public key for it. The sessions will never be read by a child.
                    terminal = object()
                    for x in rows:
                        keys[x.world] = terminal
                    self.stats['tree_settled_screens'] += len(rows)
                    continue
                classes = []
                for x in rows:
                    s = x.session
                    # Keep the public renderer's legal/hand refresh on live branches.
                    legal = s.legal_actions()
                    packed = s._export()
                    deck = sorted(packed.zone[0][:packed.zone_n[0]])
                    witness = packed, legal, deck
                    for representative, members in classes:
                        if interchangeable(witness, representative):
                            members.append(x)
                            break
                    else:
                        classes.append((witness, [x]))
                for _, members in classes:
                    # Different witness classes can still have the same public
                    # screen. The full projection decides those cases exactly.
                    if len(classes) > 1 or whole:
                        value = canonical(members[0])
                        self.stats['tree_full_screens'] += 1
                    else:
                        value = object()
                    self.stats['tree_witness_hits'] += len(members) - 1
                    for x in members:
                        keys[x.world] = value
            return keys

        def screen(self, line):
            keys = getattr(self, '_prepared_screen_keys', None)
            return super().screen(line) if keys is None else keys[line.world]

        def collect(self, lines, results, log_inner, depth=0, plan=None):
            # The stock early exit never constructs information sets.
            if (len(lines) < 2 or all(x.path == lines[0].path for x in lines[1:])
                    or self.deadline is not None):
                return super().collect(lines, results, log_inner, depth, plan)
            first = lines[0].session
            if (type(first) is not NativeExamSession or any(
                    type(x.session) is not NativeExamSession
                    or x.session._round is not first._round or x.session.config is not first.config
                    for x in lines)):
                return super().collect(lines, results, log_inner, depth, plan)
            previous = getattr(self, '_prepared_screen_keys', None)
            self._prepared_screen_keys = self._partition(lines, plan)
            try:
                return super().collect(lines, results, log_inner, depth, plan)
            finally:
                self._prepared_screen_keys = previous

    return PartitionSearch
