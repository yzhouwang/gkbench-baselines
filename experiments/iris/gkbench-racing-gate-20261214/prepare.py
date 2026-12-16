from pathlib import Path
import json,random,hashlib,collections
D=Path(__file__).resolve().parent
W=D.parent
OLD=W/'gkbench-hif-mix-routed-20261214'
def read(f):return json.loads(f.read_bytes())
def save(f,obj):
    data=json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=1)+'\n'
    if f.exists():assert f.read_text()==data
    else:f.write_text(data)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    roster={u['question']:{k:u[k] for k in ('question','plan','mechanic','family')} for u in read(OLD/'panel.json')}
    assert len(roster)==120 and collections.Counter(u['mechanic'] for u in roster.values())=={'stance':22,'full_power':11,'aggressive':45,'review':14,'lesson_buff':18,'parameter_buff':10}
    avoid={18291253}
    def scan(z):
        if isinstance(z,dict):
            if str(z.get('seed')).isdigit():avoid.add(int(z['seed']))
            if isinstance(z.get('avoid'),dict):
                for v in z['avoid'].values():
                    if isinstance(v,list):avoid.update(int(t) for t in v if str(t).isdigit())
            for v in z.values():
                if isinstance(v,(dict,list)):scan(v)
        elif isinstance(z,list):
            for v in z:
                if isinstance(v,(dict,list)):scan(v)
    files=set()
    for pat in ('gkbench-*/panels/*.json','gkbench-*/panel.json','gkbench-*/deals.json','gkbench-*/pools/*.json','gkbench-*/machine-tree/panels/*.json','uinet22-*/units/*.json','gkbench-*/fresh.json','gkbench-*/held.json','gkbench-*/focus.json','gkbench-*/parity-cases.json'):
        files.update(f for f in W.glob(pat) if f.parent!=D and f.stat().st_size<90000000)
    for f in sorted(files):scan(read(f))
    previous=set(avoid)
    # One fresh deal per slot in each of 120 questions.
    panel=[]
    for slot in range(8):
        batch=[]
        for q,meta in sorted(roster.items()):
            n=0
            while True:
                seed=int.from_bytes(hashlib.sha256(f'Rgate-full-20261214-v1|{q}|{slot}|{n}'.encode()).digest()[:8],'big')%2147483646+1
                if seed not in avoid:break
                n+=1
            avoid.add(seed)
            batch.append(dict(**meta,slot=slot,seed=seed))
        random.Random(14202612+slot).shuffle(batch)
        panel.extend(batch)
    seeds={r['seed'] for r in panel}
    assert len(panel)==len(seeds)==960 and not seeds&previous
    save(D/'panel.json',panel)
    save(D/'fresh.json',dict(digest=digest(D/'panel.json'),files=len(files),seeds_checked=len(previous),intersection=len(seeds&previous),families=len({r['family'] for r in panel})))
    save(D/'sources.json',{str(f.relative_to(W)):digest(f) for f in sorted(files)})
    print(read(D/'fresh.json'))
if __name__=='__main__':main()
