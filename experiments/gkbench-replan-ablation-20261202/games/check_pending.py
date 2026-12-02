"""Retry only a missing prespecified receipt, using the frozen runner and identical inputs."""
import argparse
from play import ARMS,HERE,PANEL,freeze,play,read
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('qid');ap.add_argument('deal',type=int);ap.add_argument('arm',choices=ARMS)
    a=ap.parse_args();freeze();q=next(q for q in read(PANEL)['questions'] if q['id']==a.qid)
    dest=HERE/'receipts'
    assert not (dest/'wall'/a.arm/a.qid/f'{a.deal}.json').exists()
    print(play((q,a.deal,a.arm,'wall',2,dest))[0])
