import json
from pathlib import Path
from statistics import median
from collections import Counter,defaultdict

here=Path(__file__).resolve().parent
rows=json.loads((here/'timings.json').read_bytes())
sums=defaultdict(Counter)
times=defaultdict(lambda:defaultdict(list))
by_screen=defaultdict(set)
for row in rows:
    mode=row['mode']; stats=sums[mode]
    stats.update(row['stats']);stats['wall']+=row['wall'];stats['cpu']+=row['cpu']
    stats['valuations']+=sum(map(len,row['matrix']))
    times[row['id']][mode].append(row['wall'])
    by_screen[row['id']].add(json.dumps(row['matrix']))
assert len(by_screen)==12 and all(len(x)==1 for x in by_screen.values())
s,b=sums['scalar'],sums['shared']
result=dict(by_mode=sums,unique_scores=s['valuations']//2,eligibility='CPU validation after candidate generation, old public policy, two worlds per screen, two counterbalanced passes; all timings exclude candidate generation.',wall_speedup=s['wall']/b['wall'],cpu_speedup=s['cpu']/b['cpu'],median_screen_speedup=median(sum(v['scalar'])/sum(v['shared']) for v in times.values()))
(here/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
t=f"""# 复用相同续局 / Identical continuation reuse

固定 12 个训练侧开发局面，每个使用冻结规划器提出的候选，两个验证牌序、两次交替计时。若两个候选在同一个确定模拟世界里实际执行了相同的根动作和随后两步，且余下都交给同一确定性公共策略，则从此到终局的得分相同。实现按这三步真实动作精确复用尾段。缓存仅在当前世界有效。

两种算法在 {result['unique_scores']} 个候选与牌序组合上逐个终分完全一致。两遍累计复用 {b['reused_tails']} 条尾段，少走 {b['avoided_steps']} 个模拟决策。原验证器与复用版的累计墙钟为 {s['wall']:.2f}、{b['wall']:.2f} 秒，CPU 时间为 {s['cpu']:.2f}、{b['cpu']:.2f} 秒。验证阶段的墙钟加速为 **{result['wall_speedup']:.2f}×**，按局面取中位数为 {result['median_screen_speedup']:.2f}×。两种算法都复用了相同公开观察下的网络选招。两机整局对照使用预先冻结的原验证器。

The timing covers validation under one frozen public continuation policy. The equivalence argument requires identical executed action prefixes, scoring world, and remaining controller state. [原始计时](timings.json) · [代码](share_tail.py)
"""
(here/'RESULTS.md').write_text(t)
print(t)
