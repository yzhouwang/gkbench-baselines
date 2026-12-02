"""Precompute replay hashes for any finished receipt. No score summaries until all pairs finish."""
from pathlib import Path
from gkbench import engine
from report import QUESTIONS, HERE, ARMS, run, audited

def main():
    engine.setup()
    kernel=Path(engine.native()[0].lib._name).resolve()
    assert engine.provenance()['rules_version']==67 and kernel.name=='libgkmscore.dylib'
    fp=run.runner.sha(kernel)
    p=HERE/'stock-audit.json'
    cache=run.read(p) if p.exists() else dict(stock_sha256=fp,receipts={})
    assert cache['stock_sha256']==fp
    root=HERE/'receipts'
    for arm in ARMS:
        for q in QUESTIONS:
            for i in range(8):
                if (root/'wall'/arm/q['id']/f'{i}.json').exists():
                    audited(root,q,i,arm,cache['receipts'])
    run.ORIGINAL_WRITE(p,cache)
    print('stock-replayed games',len(cache['receipts']))
if __name__=='__main__':main()
