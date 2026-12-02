"""Observe UINet ranks where the policies first actually play different legal moves."""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'gkbench-baselines-release/algorithms'),str(ROOT/'gkbench-p3-full-20261201')]
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib')
from gkbench import engine
from gkbench.referee import Referee
from ghl_uinet_prior import PublicPolicy
from npc_runtime import install

def read(path):return json.loads(path.read_bytes())

def main():
    engine.setup();install()
    net=PublicPolicy(threads=1)
    output={}
    with (HERE/'scores.csv').open() as fp:
        games=list(csv.DictReader(fp))
    for arm1,arm2 in [('context','fan'),('context','draw'),('draw','fan')]:
        counts=Counter()
        detailed=[]
        for row in games:
            idx=row[f'{arm1}_{arm2}_first_move_diff']
            if idx=='':
                counts['identical_games']+=1
                continue
            idx=int(idx)
            rec=[read(HERE/'receipts/wall'/arm/row['id']/(row['slot']+'.json')) for arm in (arm1,arm2)]
            root=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/(row['id']+'.json')),int(row['seed']))
            for i in range(idx):
                first=rec[0]['moves'][i]['action'];second=rec[1]['moves'][i]['action']
                assert first==second
                root.step(tuple(first))
            obs=root.obs()
            legal=[tuple(a) for a in obs['legal']]
            probabilities=net.probabilities(obs)
            ordered=sorted(range(len(legal)),key=lambda i:(-probabilities[i],legal[i]))
            actual=[tuple(r['moves'][idx]['action']) for r in rec]
            ranks=[ordered.index(legal.index(a))+1 for a in actual]
            assert actual[0]!=actual[1]
            meta=[r['moves'][idx]['metrics'] for r in rec]
            open_sizes=[m.get('initial_credit') for m in meta]
            menus=[{tuple(a) for a,_ in m.get('root_values',[])} for m in meta]
            counts['same_evaluated_root_menu']+=bool(menus[0]) and menus[0]==menus[1]
            counts['same_world_count']+=meta[0].get('sampled_worlds')==meta[1].get('sampled_worlds')
            counts['changed_games']+=1
            counts[f'{arm1}_rank_{ranks[0]}']+=1
            counts[f'{arm2}_rank_{ranks[1]}']+=1
            counts['smaller_neural_rank' if ranks[0]<ranks[1] else 'larger_neural_rank']+=1
            counts['more_than_two_legal']+=len(legal)>2
            counts['different_budget_credit']+=open_sizes[0]!=open_sizes[1]
            detailed.append(dict(id=row['id'],family=row['family'],slot=int(row['slot']),seed=int(row['seed']),
                                 move_index=idx,turn=obs['exam']['turn'],legal=len(legal),
                                 choice=actual,rank=ranks,public_screen_sha=hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest(),
                                 probabilities=[probabilities[legal.index(a)] for a in actual],starting_credit=open_sizes,search_menu=[sorted(m) for m in menus],
                                 sampled_worlds=[m.get('sampled_worlds') for m in meta]))
        output[f'{arm1}/{arm2}']=dict(counts=counts,screens=detailed)
    (HERE/'first-divergences.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    for name,r in output.items():print(name,r['counts'])
if __name__=='__main__':main()
