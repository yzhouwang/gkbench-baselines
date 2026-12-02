"""Fetch atomic LAN receipts for independent replay, until complete or the cutoff."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time

HERE=Path(__file__).resolve().parent
META=json.loads((HERE/'panel.json').read_text())
CUTOFF=datetime.fromisoformat(META['cutoff']).timestamp()
SOURCE='yuzhouwang@192.168.100.93:ghl/first-conflict-confirm-1356/gkbench-anomaly-confirm-20261202/match/receipts/'
SSH='ssh -o HostKeyAlias=100.104.147.74 -o BatchMode=yes -o ConnectTimeout=6 -i /Users/yuzhouwang/.ssh/id_ed25519_5090'
ROOT=HERE/'receipts'

def main():
    while True:
        copied=subprocess.run(['rsync','-az','--timeout=25','--exclude','*.tmp','-e',SSH,SOURCE,str(ROOT)+'/'])
        if not copied.returncode:
            subprocess.run(['bash',str(HERE/'env.sh'),'audit_traces.py'],check=True)
        counts={arm:len(list((ROOT/'wall'/arm).glob('*/*.json'))) for arm in ('fan','challenger')}
        print(datetime.now().isoformat(timespec='seconds'),counts,flush=True)
        if min(counts.values())==256 or time.time()>=CUTOFF:
            break
        time.sleep(min(45,max(.1,CUTOFF-time.time())))
    subprocess.run(['bash',str(HERE/'env.sh'),'report.py'],check=True)
    subprocess.run(['python3',str(HERE/'interventions.py')],check=True)
    subprocess.run(['python3',str(HERE/'render.py')],check=True)
if __name__=='__main__':main()
