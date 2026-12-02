"""Plot the observed computation and score of the five cap-matched policies."""
import csv
import json
import math
from pathlib import Path
from collections import defaultdict

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter
import numpy as np

HERE=Path(__file__).resolve().parent
LABELS=dict(old='原公开策略',new='学习公开策略',old_plan='原策略＋条件规划',new_plan='学习策略＋条件规划',fan='FanBudget')
STYLES=dict(old=('#2665a0','o'),new=('#ba5627','o'),old_plan=('#2665a0','D'),new_plan=('#ba5627','D'),fan=('#293844','s'))

def main():
    results=json.loads((HERE/'summary.json').read_bytes())
    with (HERE/'scores.csv').open() as f:
        rows=list(csv.DictReader(f))
    host_cost=results['hosts']
    font=Path('/System/Library/Fonts/STHeiti Light.ttc')
    if font.exists():
        font_manager.fontManager.addfont(str(font))
        mpl.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
    fig,ax=plt.subplots(figsize=(9,5.5),layout='constrained')
    for arm,label in LABELS.items():
        groups=defaultdict(lambda:defaultdict(list))
        for r in rows:
            num,den=int(r[arm]),int(r['fan'])
            if min(num,den)<=0:
                raise ValueError('Plot expects positive pairs throughout. Check report.')
            groups[r['specialty']][r['family']].append(math.log(num/den))
        cube=np.array([list(v.values()) for v in groups.values()])
        length=cube.shape[-1]
        rng=np.random.default_rng(20261202)
        byfam=np.take_along_axis(cube[None],rng.integers(2,size=(20000,6,2,1)),axis=2)
        nested=np.take_along_axis(byfam,rng.integers(length,size=(20000,6,2,length)),axis=3)
        y=100*np.exp(cube.mean())
        lo,hi=100*np.exp(np.quantile(nested.mean(axis=(1,2,3)),[0.025,0.975]))
        shares=[c[arm]['counters']['policy_cpu_seconds']/c['fan']['counters']['policy_cpu_seconds'] for c in host_cost.values()]
        x=100*np.exp(np.mean(np.log(shares)))
        color,marker=STYLES[arm]
        ax.errorbar(x,y,yerr=[[max(0,y-lo)],[max(0,hi-y)]],fmt=marker,label=label,color=color,
                    capsize=5,markersize=9,elinewidth=1.6,markeredgecolor='white',markeredgewidth=.8,zorder=4)
    fig.suptitle('HIF 终局得分与在线计算成本',x=.09,ha='left',fontsize=18)
    ax.set_title(f"12 个题族，{results['deals']} 个配对牌序；误差线为按专精、题族与牌序重抽的 95% 区间",
                 loc='left',fontsize=10,color='#415261',pad=14)
    ax.axhline(100,linewidth=1,linestyle='--',color='#718090')
    ax.axvline(100,linewidth=.8,linestyle=':',color='#a1adb8')
    ax.set_xscale('log')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v:g}%'))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v:g}%'))
    ax.set_xlabel('在线 CPU 成本（各机器先对 FanBudget 归一，横轴为对数）',labelpad=10)
    ax.set_ylabel('配对终局几何比分（FanBudget = 100%）')
    ax.grid(axis='y',alpha=.22)
    ax.spines[['top','right']].set_visible(False)
    ax.legend(loc='upper left',bbox_to_anchor=(1.0,1),frameon=False,fontsize=10)
    fig.savefig(HERE/'score-cost.png',dpi=175,facecolor='white')
    plt.close(fig)

if __name__=='__main__':
    main()
