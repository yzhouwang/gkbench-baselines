"""Verify baseline stock trajectories without returning or summarizing any scores."""
from pathlib import Path
from gkbench import engine
from report import QUESTIONS, HERE, run, audited

def main():
    engine.setup()
    kernel=Path(engine.native()[0].lib._name).resolve()
    assert kernel.name=='libgkmscore.dylib' and engine.provenance()['rules_version']==67
    fp=run.runner.sha(kernel)
    store=HERE/'stock-audit.json'
    cache=run.read(store) if store.exists() else dict(stock_sha256=fp,receipts={})
    assert cache['stock_sha256']==fp
    root=HERE/'receipts'
    processed=0
    for q in QUESTIONS:
        for i in range(8):
            path=root/'wall/fan'/q['id']/f'{i}.json'
            if path.exists():
                audited(root,q,i,'fan',cache['receipts']);processed+=1
    run.ORIGINAL_WRITE(store,cache)
    print('stock-replayed games',processed)
if __name__=='__main__':main()
