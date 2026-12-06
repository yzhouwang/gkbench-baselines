"""Run repeatable native checks on a local GKBench practice loadout."""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import random


def bind(path, params_type, prior_type, result_type, rng, *, profile_panel=False):
    from GakumasCLI.native.layout import GkmsState
    from GakumasCLI.native.mcompile import MasterDesc, RoundDesc

    lib = C.CDLL(str(path))
    # GCC records function first-use order in its profile. Preserve the two ABI
    # probes and their order from the published workstation training harness.
    if lib.gk_state_size() != C.sizeof(GkmsState):
        raise ValueError(f'Game state layout mismatch in {path}')
    sizes = [('result', result_type)] if profile_panel else [('params', params_type), ('result', result_type)]
    for name, typ in sizes:
        if getattr(lib, f'gk_search_{name}_size')() != C.sizeof(typ):
            raise ValueError(f'Search {name} layout mismatch in {path}')
    if not profile_panel and lib.gk_prior_table_size() != C.sizeof(prior_type):
        raise ValueError(f'Prior table layout mismatch in {path}')
    lib.gk_new.argtypes = []
    lib.gk_new.restype = C.c_void_p
    lib.gk_import.argtypes = [C.c_void_p, C.POINTER(GkmsState), C.POINTER(MasterDesc), C.POINTER(RoundDesc)]
    lib.gk_import.restype = None
    lib.gk_free.argtypes = [C.c_void_p]
    lib.gk_free.restype = None
    search = lib.gk_policy_search
    search.argtypes = [C.c_void_p, C.POINTER(params_type), C.POINTER(prior_type), C.POINTER(result_type)]
    witness = lib.gk_copy_search_rng if rng else None
    if witness is not None:
        witness.argtypes = [C.POINTER(C.c_uint32), C.POINTER(C.c_int32)]
        witness.restype = None
    return lib, search, witness


def fingerprint(bound, state, descriptor, params, prior, result_type, route_only):
    lib, run, witness = bound
    result = result_type()
    # Each build owns its Core layout. Only the portable game state and immutable
    # descriptors may cross from the fixture generator into the target library.
    root = lib.gk_new()
    if not root:
        raise MemoryError('Cannot allocate a native verification root')
    try:
        lib.gk_import(root, C.byref(state), C.byref(descriptor.md), C.byref(descriptor.rd))
        status = run(root, C.byref(params), C.byref(prior), C.byref(result))
    finally:
        lib.gk_free(root)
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
    p.add_argument('--workstation-panel', action='store_true',
                   help='replay the four-fixture, 127-query GCC training workload with --reference as fixture generator')
    args = p.parse_args()
    if args.rng_witness and args.route_only:
        p.error('--rng-witness requires complete internal-result comparison')
    if args.transitions < 1:
        p.error('--transitions must be positive')
    files = [p.resolve() for p in args.loadout]
    documents = [json.loads(f.read_text(encoding='utf-8-sig')) for f in files]
    loadouts = [doc.get('loadout', doc) for doc in documents]
    if args.workstation_panel:
        if not args.reference or args.seed != 31751 or args.transitions != 10000:
            p.error('--workstation-panel requires --reference and the standard seed and 10k budget')
        manifest = json.loads(Path(__file__).with_name('profile-loadouts.json').read_bytes())
        digests = [hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False,
                   separators=(',', ':')).encode()).hexdigest() for doc in loadouts]
        if digests != [x['loadout_sha256'] for x in manifest]:
            p.error('Supply the four frozen fixture files in profile-loadouts.json order')
    libs = [args.library.resolve()]
    if args.reference:
        libs.append(args.reference.resolve())
    driver = args.reference.resolve() if args.workstation_panel else libs[0]
    os.environ['GKMSCLIGPU_LIB'] = os.environ['UINET_NATIVE_LIB'] = str(driver)
    from gkbench import engine
    engine.setup()
    from gkbench.referee import Referee
    from GakumasCLI.native.native_search import SearchParams, SearchResult, PriorTable
    from GakumasCLI.scenario.exam_session import greedy_policy
    from uinet.teacher import search

    solvers = [bind(lib, SearchParams, PriorTable, SearchResult, args.rng_witness,
                    profile_panel=args.workstation_panel) for lib in libs]
    signature = hashlib.sha256()
    okay = refused = 0
    prior = engine.prior()
    teacher = search()
    for index, (file, loadout) in enumerate(zip(files, loadouts)):
        ref = Referee(loadout, args.seed + index)
        rng = random.Random((6037 if args.workstation_panel else args.seed) + index)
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
        locations = {0, len(states)//2, len(states)-1}
        if args.workstation_panel:
            locations = {0, len(states)//3, 2*len(states)//3, len(states)-2, len(states)-1}
        for i in sorted(locations):
            world = states[i]
            for action in sorted(world.legal_actions()):
                child = world.clone()
                child.step(action, observe=False)
                if child.finished:
                    continue
                nat = child.search_tables()
                try:
                    table, owner = teacher.prior_table(child, prior, nat)
                    search_seed = 182 + (i % 8 if args.workstation_panel else i)
                    params = SearchParams(seed=search_seed, variant=2, levels=2, iterations=8,
                                          stabilization=3, persist_policy=True,
                                          transitions=args.transitions, deadline=-1.0)
                    state = child._export()
                    records = [fingerprint(solver, state, child._round, params, table, SearchResult, args.route_only)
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
    if args.workstation_panel and (okay, refused) != (124, 3):
        raise ValueError(f'Workstation panel expected 124 completed and 3 refused; got {okay} and {refused}')
    print(json.dumps(dict(completed=okay, refused=refused, compared=len(libs)==2,
                          rng_checked=args.rng_witness, digest=signature.hexdigest())))


if __name__ == '__main__':
    main()
