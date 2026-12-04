"""Paired hidden worlds, built on private clones of the SDK-scrubbed session."""
import ctypes
import random

from .core import Line
from .screen import verified_layout


def paired_orders(slots, seed, count):
    rng = random.Random(seed)
    prefix = min(4, len(slots))
    for i in range(0, count, 2):
        # The baseline consumes a fourth random word even for a reversed tail.
        first, permutation_seed, second, _ = (rng.getrandbits(32) for _ in range(4))
        ordered = slots.copy()
        random.Random(permutation_seed).shuffle(ordered)
        yield i, ordered, first or 1
        yield i + 1, ordered[:prefix] + ordered[prefix:][::-1], second or 1


def make_worlds(canonical, seed, count):
    """Pairs share four draws and reverse the rest. The two game RNG states stay independent."""
    from GakumasCLI.native.native_session import L, NativeExamSession, ZONE
    if count <= 0 or count % 2:
        raise ValueError("S2 needs a positive, even world count")
    if type(canonical) is not NativeExamSession or canonical.shadow is not None:
        raise ValueError("S2 requires a native GKBench session without a shadow")

    worlds = []
    if not verified_layout():
        # The public editing API also handles other rules-67 layout builds.
        positions = list(range(len(canonical.deck.deck)))
        for index, order, game_rng in paired_orders(positions, seed, count):
            child = canonical.clone()

            def reorder(view):
                pile = view.deck.deck
                pile[:] = [pile[i] for i in order]

            child.edit(reorder)
            child.deck.rng.state = game_rng
            worlds.append(Line(child, index))
        return worlds

    # Each native slot identifies a card instance with its upgrades and metadata.
    # gk_import copies this private struct synchronously into each new child.
    state = L.GkmsState.from_buffer_copy(canonical._export())
    zone = ZONE["deck"]
    slots = state.zone[zone][:state.zone_n[zone]]
    md_ptr, rd_ptr = ctypes.byref(canonical._round.md), ctypes.byref(canonical._round.rd)
    state_ptr = ctypes.byref(state)
    for index, order, game_rng in paired_orders(slots, seed, count):
        child = canonical.clone()
        state.zone[zone][:len(slots)] = order
        state.rng = game_rng
        child._lib.gk_import(child._core, state_ptr, md_ptr, rd_ptr)
        child._dirty()
        child._stats.edits += 1
        worlds.append(Line(child, index))
    return worlds
