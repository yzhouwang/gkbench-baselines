"""Cross-check all four full-game players and plot matched score contrasts."""
import csv
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import fmean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, ticker


HERE = Path(__file__).resolve().parent
SETS = {"hajime":"初", "hif":"HIF", "nia":"NIA", "idolroad":"偶像之路", "u-yzhouwang-723768":"个人集合"}


def read(path):
    return json.loads(path.read_bytes())


def main():
    panel = read(HERE/"bench/panel.json")["questions"]
    counts = {}
    tables = {}
    for arm in ("fan","draw","context","greedy"):
        ledger = HERE/("greedy/verified.json" if arm == "greedy" else f"bench/verified-{arm}.json")
        by_deal = {(v["id"],v["seed"]):v for v in read(ledger)["verified"]}
        assert len(by_deal) == 186
        tables[arm] = by_deal
        counts[arm] = sum(v["moves"] for v in by_deal.values())
    bench=read(HERE/"bench/summary.json")
    greedy=read(HERE/"greedy/summary.json")
    summary = {"greedy":greedy["direct_greedy_vs_fan"]}
    summary.update({a:bench["contrasts"][f"{a}/fan"]["main"] for a in ("draw","context")})
    data = []
    for q in panel:
        for s in q["seeds"]:
            cell = {k:q[k] for k in ("id","family","collection","plan")} | {"seed":s}
            for arm,table in tables.items():
                cell[arm]=int(table[q["id"],s]["score"])
            data.append(cell)
    with (HERE/"four-policies.csv").open("w") as out:
        writer=csv.DictWriter(out,fieldnames=data[0])
        writer.writeheader()
        writer.writerows(data)
    for arm,m in summary.items():
        values = defaultdict(lambda:defaultdict(list))
        for r in data:
            if min(r[arm],r["fan"])>0:
                values[r["collection"]][r["family"]].append(math.log(r[arm]/r["fan"]))
        means={k:fmean(fmean(v) for v in fs.values()) for k,fs in values.items()}
        for k,t in means.items():
            assert abs(100*math.expm1(t)-m["by_collection"][k]["pct"])<1e-8
        assert abs(100*math.expm1(fmean(means.values()))-m["pct"])<1e-8
    (HERE/"audit.json").write_text(json.dumps(dict(paired_games=len(data), replayed_games=sum(len(v) for v in tables.values()),
       replayed_moves=counts, families=len({r["family"] for r in data})),indent=2)+"\n")

    font="/System/Library/Fonts/Hiragino Sans GB.ttc"
    font_manager.fontManager.addfont(font)
    plt.rcParams.update({"font.family":font_manager.FontProperties(fname=font).get_name(),
                         "axes.unicode_minus":False, "font.size":10})
    fig,axes=plt.subplots(1,2,figsize=(10.7,5.1),sharey=True,gridspec_kw={"width_ratios":[1,1.45]})
    fig.subplots_adjust(top=.78,left=.16,right=.97,bottom=.19,wspace=.27)
    fig.suptitle("四种策略在相同 186 副新牌序上的终分",x=.035,ha="left",y=.98,fontsize=18)
    fig.text(.035,.877,"以原版 FanBudget 为基准，标出五集合等权及各集合的几何终分变化和 95% 配对区间。",fontsize=10)
    keys = [None,*SETS]
    for ax, configs,title in [
        (axes[0],[("greedy","UINet 直接出招","#5E7188",0.)],"直接使用网络"),
        (axes[1],[("draw","固定卡价（上一版）","#B56337",.13),("context","随局面调价（新版）","#007B6D",-.13)],"加入抽牌估值的搜索")]:
        ax.set_title(title,loc="left",fontsize=12)
        ax.axvline(0,color="#4b5260",linewidth=.8,ls="--")
        for alg,name,color,offset in configs:
            for i,key in enumerate(keys):
                m = summary[alg] if key is None else summary[alg]["by_collection"][key]
                y=len(keys)-1-i+offset
                ax.plot(m["ci_pct"],[y,y],c=color,lw=1.8,alpha=.85)
                ax.scatter(m["pct"],y,color=color,s=27,label=name if i==0 else None,zorder=3)
        ax.set_yticks(range(len(keys)),[SETS.get(k,"五集合等权") for k in keys[::-1]])
        ax.set_ylim(-.55,len(keys)-.45)
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x,_:f"{x:.0f}%"))
        ax.grid(axis="x",c="#d9dfe1",lw=.6)
        ax.tick_params(length=0)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.legend(loc="upper left",bbox_to_anchor=(0,-.07),frameon=False,ncol=len(configs),fontsize=9)
    fig.savefig(HERE/"whole-games.png",dpi=170,bbox_inches="tight",facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
