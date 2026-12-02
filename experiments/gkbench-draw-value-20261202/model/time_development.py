"""Hot, alternating same-screen timings, separate from correctness replay overhead."""
import json
from pathlib import Path
import random
from types import SimpleNamespace
import time

from gate import DrawValueFanBudget, FanBudget, HERE, engine, install, select_screens


def main():
    engine.setup()
    install()
    arms = {"stock":FanBudget(threads=2), "draw":DrawValueFanBudget(threads=2)}
    trials = []
    for q,ref,i,seed in select_screens():
        obs=ref.obs()
        w=ref.sample_world(random.Random("paired-draw-cost-gate/" + q["id"]))
        for rep,order in enumerate((("stock","draw"),("stock","draw"),("draw","stock"),("stock","draw"),("draw","stock"))):
            for name in order:
                ctx=SimpleNamespace(obs=obs,worlds=lambda n:[w.clone()] if n==1 else [],deadline=None,
                                    budget=0.,record_incumbent=lambda a:None)
                player=arms[name]
                player.bank=0
                cpu,wall=time.process_time(),time.monotonic()
                move=player.decide(ctx)
                cpu,wall=time.process_time()-cpu,time.monotonic()-wall
                assert tuple(move.action) in ref.legal()
                if rep:
                    trials.append(dict(family=q["family"],plan=q["plan"],seed=seed,i=i,arm=name,rep=rep,
                                       cpu=cpu,wall=wall,move=list(move.action)))
    totals={name:sum(r["cpu"] for r in trials if r["arm"]==name) for name in arms}
    summary=dict(screens=3,repeats_per_screen_per_arm=4,decision_cpu_seconds=totals,
                 delta_percent=100*(totals["draw"]/totals["stock"]-1),rows=trials)
    (HERE/"timing.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("Decision CPU seconds",totals,"difference %",summary["delta_percent"])


if __name__=="__main__":
    main()
