"""Score intervals and measured CPU of predeclared comparisons on the independent panel."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

HERE=Path(__file__).resolve().parent
def read(p):return json.loads((HERE/p).read_bytes())

def draw(rows,out):
    font="/System/Library/Fonts/Hiragino Sans GB.ttc"
    font_manager.fontManager.addfont(font)
    plt.rcParams.update({'font.family':font_manager.FontProperties(fname=font).get_name(),'font.size':12,'axes.unicode_minus':False})
    fig,(score,cpu)=plt.subplots(1,2,figsize=(10.4,.75*len(rows)+2.35),gridspec_kw={'width_ratios':[1.45,1]},sharey=True)
    fig.subplots_adjust(left=.24,right=.97,wspace=.14,top=.76,bottom=.17)
    fig.suptitle('重洗抽牌罚项与原版 FanBudget 的实测差距',x=.055,y=.965,ha='left',fontsize=19,fontweight='bold')
    fig.text(.055,.87,'终分按题族等权，横线为 95% 区间。每行的 CPU 均与同机、同牌序的原版比较。',fontsize=11,color='#48505b')
    for i,(name,r) in enumerate(rows):
        y=len(rows)-1-i
        lo,hi=r['ci_pct'];v=r['pct']
        score.plot([lo,hi],[y,y],lw=2,color='#17645a',solid_capstyle='round')
        score.plot(v,y,'o',color='#17645a',ms=7)
        score.annotate(f'{v:+.1f}%',(v,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=10)
        val=r['cpu_pct']
        cpu.plot([0,val],[y,y],lw=2,color='#4d6884')
        cpu.plot(val,y,'o',ms=6,color='#4d6884')
        cpu.annotate(f'{val:+.1f}%',(val,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=10)
    score.set_yticks(range(len(rows)),[x[0] for x in reversed(rows)],fontsize=11)
    for ax,title in [(score,'终局成绩变化'),(cpu,'实际 CPU 变化')]:
        ax.set_title(title,fontsize=12,loc='left',pad=10)
        ax.axvline(0,lw=.9,color='#6e7680',ls='--')
        ax.grid(axis='x',color='#e0e3e6');ax.set_axisbelow(True)
        ax.set_ylim(-.5,len(rows)-.15)
        ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v,_:f'{v:.0f}%'))
        ax.tick_params(axis='both',length=0,pad=5,color='#444')
        for spine in ax.spines.values():spine.set_visible(False)
        ax.margins(x=.16)
    fig.savefig(out,dpi=180,facecolor='white',bbox_inches='tight');plt.close(fig)

if __name__=='__main__':
    direct=read('fanreplica/descriptive-union.json')
    calibrated=read('calibrated/summary.json')
    confirmation=read('calibrated-confirm-v2/summary.json')
    rows=[
        ('FanBudget 加罚 · 105 对',dict(direct,cpu_pct=direct['decision_cpu_pct'])),
        ('校准罚项 · 已测题族 70 对',dict(calibrated['contrasts'],cpu_pct=calibrated['elapsed_cpu_pct'])),
        (f"校准罚项 · 新题族 {confirmation['contrasts']['complete_pairs']} 对",dict(confirmation['contrasts'],cpu_pct=confirmation['elapsed_cpu_pct'])),
        ('16 牌序简化搜索 · 60 对',read('replication/summary.json')['contrasts']['on/fan']),
        ('30 牌序简化搜索 · 60 对',read('budget30/summary.json')['contrasts']['on30/fan']),
    ]
    draw(rows,HERE/'comparison.png')
