"""Start the cap control after the main run only if full-arm CPU differs by more than 5%."""
import json
from pathlib import Path
import subprocess
import time
HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
ARMS=('fan','draw','context')
def main():
    until=time.monotonic()+2400
    while time.monotonic()<until:
        files={a:sorted((PARENT/'receipts/wall'/a).glob('*/*.json')) for a in ARMS}
        if any((PARENT/'errors').glob('*/*/*.json')):raise RuntimeError('Main game failure')
        if all(len(p)==186 for p in files.values()):break
        time.sleep(5)
    else:raise TimeoutError('Full panel incomplete')
    total={}
    for arm,paths in files.items():
        total[arm]=sum(m['metrics'].get('policy_cpu_seconds',0) for p in paths for m in json.loads(p.read_bytes())['moves'])
    need=(max(total.values())/min(total.values())-1)>.05
    (HERE/'trigger.json').write_text(json.dumps(dict(decision_cpu=total,additional_control_needed=need),indent=2)+'\n')
    print(total,need,flush=True)
    if need:
        subprocess.run(['bash',str(PARENT/'env.sh'),'cap/run_cap.py'],check=True)
if __name__=='__main__':main()
