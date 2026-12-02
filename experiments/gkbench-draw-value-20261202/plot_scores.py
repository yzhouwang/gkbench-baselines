"""Plot collection-level paired score estimates and same-host decision CPU changes."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, ticker

HERE = Path(__file__).resolve().parent
NAMES = {"hajime": "初", "nia": "NIA", "hif": "HIF", "idolroad": "偶像之路",
         "u-yzhouwang-723768": "个人集合"}


def main():
    report = json.loads((HERE / "bench/summary.json").read_bytes())
    overall = report["main"]
    rows = [("五集合等权", overall, report["equal_collection_decision_cpu_pct"])]
    for code, label in NAMES.items():
        group = overall["by_collection"][code]
        rows.append((f"{label}　{group['pairs']} 对", group, report["collection_cpu_seconds_per_game"][code]["pct"]))
    font = "/System/Library/Fonts/Hiragino Sans GB.ttc"
    font_manager.fontManager.addfont(font)
    plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name(),
                         "axes.unicode_minus": False, "font.size": 11})
    fig, (score, cpu) = plt.subplots(1, 2, figsize=(9.5, 4.8), sharey=True,
                                     gridspec_kw={"width_ratios": [1.8, 1]})
    fig.subplots_adjust(left=.20, right=.95, top=.79, bottom=.12, wspace=.25)
    fig.suptitle("配对抽牌估值相对 FanBudget 的实战结果", x=.04, ha="left", y=.98, fontsize=17)
    fig.text(.04,.89,"同题、同牌序、同工作站。横线为终分变化的 95% 区间。", color="#414955")
    for i, (_, rec, time_diff) in enumerate(rows):
        y = len(rows)-i-1
        low, high = rec["ci_pct"]
        value = rec["pct"]
        score.plot([low, high], [y, y], color="#157463", lw=2)
        score.plot(value, y, "o", color="#157463")
        score.annotate(f"{value:+.1f}%", (value,y), xytext=(0,6), textcoords="offset points", ha="center", fontsize=9)
        cpu.plot([0,time_diff], [y,y], lw=2, color="#526e8c")
        cpu.plot(time_diff,y,"o",color="#526e8c")
        cpu.annotate(f"{time_diff:+.1f}%", (time_diff,y), xytext=(0,6), textcoords="offset points",ha="center",fontsize=9)
    score.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
    for ax, label in [(score,"终局几何分数变化"), (cpu,"每局决策 CPU 变化")]:
        ax.set_title(label, loc="left", fontsize=11)
        ax.axvline(0,color="#656b74",ls="--",lw=.8)
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v,_:f"{v:.0f}%"))
        ax.grid(axis="x", color="#dce2e6", lw=.7)
        ax.set_axisbelow(True)
        ax.set_ylim(-.5,len(rows)-.2)
        ax.margins(x=.17)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.savefig(HERE/"scores.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
