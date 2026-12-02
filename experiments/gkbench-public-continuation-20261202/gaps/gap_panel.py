"""Choose early and later non-forced public screens without using any score field."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
ARCHIVE = WORK / 'gkbench-first-conflict-20261202/match'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_bytes())

def main():
    selected = []
    for q in read(ARCHIVE/'panel.json')['questions']:
        for slot in (0, 1):
            path = ARCHIVE/'receipts/wall/base'/q['id']/f'{slot}.json'
            moves = read(path)['moves']
            ok = [i for i, m in enumerate(moves) if m['metrics'].get('legal_count',0) >= 3 and
                  not m['metrics'].get('cutoff') and not m['metrics'].get('hard_timeout')]
            half = (len(ok)+1)//2
            choices = ok[:half] if slot==0 else ok[half:]
            pick = min(choices,key=lambda i: hashlib.sha256(f"public-gap/r67/{q['id']}/{slot}/{i}".encode()).digest())
            selected.append(dict(id=q['id'],family=q['family'],specialty=q['specialty'],slot=slot,index=pick,
                                 receipt=str(path.relative_to(WORK)),receipt_sha=sha(path)))
    doc=dict(states=selected, root_select_worlds=4, confirm_worlds=8, family_count=12,
      endpoint="Candidate: choose winner among all legal vs prior top two on four selection worlds under the old public tail; compare winners on eight fresh paired worlds. Ranking: same procedure inside recorded FanBudget's menu compared to its actual decision, both under old public tail. Continuation: fix a publicly selected preparation or default root, choose between old and learned tails on four selection worlds, verify on eight; also compare learned against old directly. Plan probe: hold each GNRPA candidate root fixed, compare a three-decision contingent plan and its pure tail, nominate on four worlds, evaluate on eight. Signed execution differences estimate these finite selection procedures. Use log1p for nominations, report geometric ratios on positive paired final scores; family and world bootstrap. No choices based on confirmation scores.",
      selection="Each of twelve heldout HIF families contributes one early slot-0 and one later slot-1 screen, with at least three legal actions. Frozen namespaces public-gaps-r67-select-v1 / public-gaps-r67-test-v1. All legal roots evaluated under old UINet; additional continuation/plan comparisons fixed before audit.",
      setup_rule="Prefer the playable card with greatest printed resource setup strength from existing frozen options.card_features, then smaller printed immediate score, then stable card identity and prior order. If none, use old policy top one and mark. A resource tag is a proxy, not proof of profitable preparation.")
    data=json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    dest=HERE/'panel.json'
    if dest.exists(): assert dest.read_text()==data
    else: dest.write_text(data)
    print(len(selected),sha(dest))
if __name__=='__main__':main()
