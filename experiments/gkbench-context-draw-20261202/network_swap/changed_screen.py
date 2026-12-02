import json,sys
from g3a import HERE,agent
from run_greedy import read,write
sys.path.insert(0,str(HERE.parent/"menu"))
import study
def main():
    agent()
    menu=HERE.parent/"menu"
    out=[]
    for r in read(HERE/"menu-rows.json"):
        if not r["selected_changed"]: continue
        full=read(menu/"rows"/(r["public_hash"]+".json"))
        o=study.rebuild(full["screen"]).obs()
        a,b=(r[k] for k in ("old_picked","g3a_picked"))
        export=dict(id=r["id"],old_action=a,new_action=b,cards=[o["hand"][m[1]] if m[0]=="play" else None for m in (a,b)])
        export["publicly_identical_printed_cards"]=export["cards"][0]==export["cards"][1]
        out.append(export)
    write(HERE/"changed-action.json",out)
    print(out)
if __name__=="__main__":main()
