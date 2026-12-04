"""Run repeatable native checks on a local GKBench practice loadout."""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import random


def bind(path, params_type, prior_type, result_type, rng):
    lib = C.CDLL(str(path))
    for name, typ in [('params', params_type), ('result', result_type)]:
        if getattr(lib, f'gk_search_{name}_size')() != C.sizeof(typ):
            raise ValueError(f'Search {name} layout mismatch in {path}')
    if lib.gk_prior_table_size() != C.sizeof(prior_type):
        raise ValueError(f'Prior table layout mismatch in {path}')
    search = lib.gk_policy_search
    search.argtypes = [C.c_void_p, C.POINTER(params_type), C.POINTER(prior_type), C.POINTER(result_type)]
    witness = lib.gk_copy_search_rng if rng else None
    if witness is not None:
        witness.argtypes = [C.POINTER(C.c_uint32), C.POINTER(C.c_int32)]
        witness.restype = None
    return search, witness


def fingerprint(bound, state, params, prior, result_type, route_only):
    run, witness = bound
    result = result_type()
    status = run(state, C.byref(params), C.byref(prior), C.byref(result))
    if status < 0 or status != result.status:
        raise RuntimeError(f'Native search failed with status {status}')
    if route_only:
        value = json.dumps([status, result.best_major, result.best_score, list(result.path[:result.n_path])]).encode()
    else:
        for i in range(result.n_curve):
            result.curve_seconds[i] = 0
        value = bytes(result)
    if witness is not None:
        mt = (C.c_uint32 * 624)()
        index = C.c_int32()
        witness(mt, C.byref(index))
        value += bytes(mt) + bytes(index)
    return status, value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('loadout', nargs='+', type=Path, help='public local exam or {"loadout": ...} JSON')
    p.add_argument('--library', required=True, type=Path)
    p.add_argument('--reference', type=Path, help='compare on the very same simulated states')
    p.add_argument('--rng-witness', action='store_true', help='both libraries must expose the test-only API')
    p.add_argument('--route-only', action='store_true', help='compare score and best route, ignoring internal search counts')
    p.add_argument('--seed', type=int, default=31751)
    p.add_argument('--transitions', type=int, default=10000)
    args = p.parse_args()
    if args.rng_witness and args.route_only:
        p.error('--rng-witness requires complete internal-result comparison')
    if args.transitions < 1:
        p.error('--transitions must be positive')
    files = [p.resolve() for p in args.loadout]
    libs = [args.library.resolve()]
    if args.reference:
        libs.append(args.reference.resolve())
    os.environ['GKMSCLIGPU_LIB'] = os.environ['UINET_NATIVE_LIB'] = str(libs[0])
    from gkbench import engine
    engine.setup()
    from gkbench.referee import Referee
    from GakumasCLI.native.native_search import SearchParams, SearchResult, PriorTable
    from GakumasCLI.scenario.exam_session import greedy_policy
    from uinet.teacher import search

    solvers = [bind(lib, SearchParams, PriorTable, SearchResult, args.rng_witness) for lib in libs]
    signature = hashlib.sha256()
    okay = refused = 0
    prior = engine.prior()
    teacher = search()
    for index, file in enumerate(files):
        doc = json.loads(file.read_text(encoding='utf-8-sig'))
        ref = Referee(doc.get('loadout', doc), args.seed + index)
        rng = random.Random(args.seed + index)
        states = []
        while not ref.finished:
            actions = ref.legal()
            if len(actions) > 1:
                states.append(ref.sample_world(rng))
            session = ref.battle.session
            choice = ('play', greedy_policy(session, list(session.deck.hand)))
            ref.step(choice if choice in actions else ('end',))
        if not states:
            raise ValueError(f'No non-forced choices in {file.name}')
        for i in sorted({0, len(states)//2, len(states)-1}):
            world = states[i]
            for action in sorted(world.legal_actions()):
                child = world.clone()
                child.step(action, observe=False)
                if child.finished:
                    continue
                nat = child.search_tables()
                try:
                    table, owner = teacher.prior_table(child, prior, nat)
                    params = SearchParams(seed=182+i, variant=2, levels=2, iterations=8,
                                          stabilization=3, persist_policy=True,
                                          transitions=args.transitions, deadline=-1.0)
                    records = [fingerprint(solver, nat.core, params, table, SearchResult, args.route_only)
                               for solver in solvers]
                    if len(records) == 2 and records[0] != records[1]:
                        raise ValueError(f'Reference mismatch in {file.name} at state {i}, move {action}')
                    status, data = records[0]
                    signature.update(data)
                    if status == 0:
                        okay += 1
                    else:
                        refused += 1
                finally:
                    nat.free()
    if not okay:
        raise ValueError('No completed native searches for these loadouts')
    print(json.dumps(dict(completed=okay, refused=refused, compared=len(libs)==2,
                          rng_checked=args.rng_witness, digest=signature.hexdigest())))


if __name__ == '__main__':
    main()
