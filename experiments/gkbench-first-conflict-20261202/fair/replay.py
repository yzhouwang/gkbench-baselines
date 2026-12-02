"""Independently replay every fresh-deck move on the stock kernel and inspect exact-tail sharing."""
import json
import os
from pathlib import Path

# Run in a fresh process before importing any engine code.
os.environ['GKMSCLIGPU_LIB'] = str(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib')
os.environ['UINET_NATIVE_LIB'] = os.environ['GKMSCLIGPU_LIB']
import audit
import fairjudge as fj
from gkbench import engine


def signature(ref):
    """Necessary state/observation match for reusing the future; bank must additionally match."""
    return (bytes(ref.battle.session._export()), json.dumps(ref.obs(), sort_keys=True))


def main():
    engine.setup()
    stocks = Path(engine.native()[0].lib._name).resolve()
    assert stocks.name == 'libgkmscore.dylib' and engine.provenance()['rules_version'] == 67
    cases, _, closed = audit.selection()
    summary = dict(stock_kernel_sha256=fj.sha(stocks), pairs=0, continuations=0, legal_steps=0,
                   unforced_steps=0, pairs_rejoining=0, reuse_unforced_upper_bound=0, by_case={})
    for case in cases:
        rec, root, order = audit.build(case['id'], case['slot'], case['turn'])
        name = case['key']
        row = dict(pairs=0, pairs_rejoining=0, reuse_unforced_upper_bound=0)
        for j in range(audit.PLAN['worlds_expanded']):
            path = audit.out_path(case,j)
            if not path.exists():
                continue
            item = audit.read(path)
            past = {}
            joined = None
            for arm in ('base','first'):
                ref = fj.sampled_deck(root, name, j, audit.DECK_DOMAIN)
                assert fj.deck_hash(ref) == item['deck_hash']
                moves = [case[arm]] + item[arm]['moves']
                remaining_nonforced = 0
                for ix, move in enumerate(moves):
                    legal = ref.legal()
                    assert tuple(move) in map(tuple, legal) and not ref.finished
                    if ix > 0 and len(legal) > 1:
                        summary['unforced_steps'] += 1
                        if arm == 'base':
                            past[ref.decisions] = signature(ref)
                        elif ref.decisions in past and past[ref.decisions] == signature(ref):
                            if joined is None: joined = ref.decisions
                        if arm == 'first' and joined is not None:
                            remaining_nonforced += 1
                    ref.step(tuple(move))
                assert ref.finished and ref.score == item[arm]['score']
                summary['legal_steps'] += len(moves)
                summary['continuations'] += 1
                row['reuse_unforced_upper_bound'] += remaining_nonforced
            row['pairs'] += 1
            row['pairs_rejoining'] += joined is not None
        for field in ('pairs','pairs_rejoining','reuse_unforced_upper_bound'):
            summary[field] += row[field]
        summary['by_case'][name] = row
    summary['analysis_complete'] = closed and summary['pairs'] == len(cases)*audit.PLAN['worlds_expanded']
    audit.write(audit.HERE/'replay.json', summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='by_case'}))


if __name__=='__main__':
    main()
