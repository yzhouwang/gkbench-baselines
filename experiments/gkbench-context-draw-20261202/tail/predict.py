from common import *

def main():
    model=ROOT/'gkbench-context-draw-20261202/model'
    sys.path.insert(0,str(model))
    from context_policy import prices_for
    from draw_policy import read_model
    static,plans=read_model()
    source.init()
    cases=read(HERE/'cases.json' if HERE.name=='extension' else PAST/'examples/cases.json')
    results=[]
    for c in cases:
        o=original(c).obs()
        table=static[str(o['exam'].get('plan') or plans[o['exam']['idol']])]
        newtable=prices_for(o);scale=source.scale(o)
        a,b=[(c[t]['id'],c[t]['u']) for t in ('a_card','b_card')]
        results.append(dict(id=c['id'],public_hash=c['public_hash'],scale=scale,
                            v1=scale*(table[a]-table[b]),v2=scale*float(newtable.get(a)-newtable.get(b))))
    write(HERE/'frozen-predictions.json',dict(v2_sha=sha(model/'context-model.json.gz'),
             v1_sha=sha(PAST/'model/draw-model.json'),rows=results))
if __name__=='__main__':main()
