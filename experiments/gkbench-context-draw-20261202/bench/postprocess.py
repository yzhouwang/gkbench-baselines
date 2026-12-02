"""Run independent replay per arm as each local transfer finishes."""
import subprocess
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ARMS=('fan','draw','context')

def run(script,*args):
    subprocess.run(['bash',str(HERE/'env.sh'),script,*args],cwd=HERE,check=True)

def main():
    deadline=time.monotonic()+45*60
    while time.monotonic()<deadline:
        if any((HERE/'errors').glob('*/*/*.json')):raise RuntimeError('Failed game')
        for arm in ARMS:
            if (HERE/f'verified-{arm}.json').is_file():continue
            files=list((HERE/'receipts/wall'/arm).glob('*/*.json'))
            if len(files)==186:
                run('verify.py',arm)
        if all((HERE/f'verified-{a}.json').is_file() for a in ARMS):
            break
        time.sleep(5)
    else:
        raise TimeoutError('Some games are missing')
    run('summarize.py')
    run('render.py')
    run('divergence.py')
if __name__=='__main__':main()
