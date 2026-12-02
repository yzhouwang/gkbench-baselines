"""Readable Chinese-first report from completed, stock-verified receipts."""
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
def read(p):
    return json.loads((HERE/p).read_bytes())
def fmt(x):
    return f"{x:+.2f}%"
def length(x):
    return " / ".join(map(str,x))
def interval(vals):
    return f"{fmt(vals[0])} 至 {fmt(vals[1])}"


def main():
    s=read("summary.json"); audits=read("stock-audit.json")
    assert audits['complete'] and not audits['failures']
    u=read("retention.json"); ts=read("retention-timing.json")
    assert all(x[a]["completed"]==2 and x[a]["same_returned_action"] for x in ts for a in ("C","D"))
    actions=s['actions']; time=s['timing']['all']; cells=s['terminal_receipts']
    assert (audits['replayed_paths'],audits['replayed_tail_moves'])==(cells['paths'],cells['moves'])
    ratios=s['comparisons']
    lines=[
        "# 准备牌之后，GNRPA 提示能否提高终局分？",
        "",
        "在 rules 67 的五个集合各选四个卡组家族，每族四个新练习牌序。每局先由正式版 FanBudget 按公开状态出牌。在预定时间窗第一次出现合格的准备牌与直接得分牌时固定准备首步，跳过必走动作，再比较下一次可选行动。判分时三臂都把余下整局交给相同的 FanBudget，且起始预算余额相同。[封存设计](design.md) · [抽样清单](panel.json)",
        "",
        "| 策略 | 到达下一次可选决策时怎样选招 |",
        "|---|---|",
        "| A 执行旧计划 | 使用准备时得到的公开 GNRPA 规则，没匹配时用 UINet 首选 |",
        "| B 保留提示重搜 | 保留 UINet 首选，允许旧提示替换原第二候选；在四个配对模拟牌序上用 UINet 打到底，比较两招 |",
        "| C 只用网络两招重搜 | 相同的四个配对牌序，相同打到底的方法，候选取 UINet 的前两招 |",
        "",
        f"80 局中有 {actions['decision']} 局到达干预点，另有 {actions['no_setup']} 局在窗口内没有合格准备机会。出现过新增可见手牌的有 {actions['visible_reveals']} 局。原提示匹配 {actions['matched']} 次，其中 {actions['hint_outside_top_two']} 次来自前两名以外；B 与 C 最终在 {actions['distinct_bc']} 局走了不同的一招。A、B、C 至少两方分歧的有 {actions['any_distinct']} 局。面板包含 Sense、Logic、Anomaly 三个计划和五种专精，未抽到好调专精。旧大规模调查或预训练中可能出现过这些配卡。",
        "",
        "## 同首步、同续行的终局分数",
        "",
        "| 配对比较 | 原始自然牌序 | 95% 区间 | 八个条件后缀 | 95% 区间 |",
        "|---|---:|---:|---:|---:|"]
    labels={"BC":"B 保留提示重搜 / C 只用网络两招","BA":"B 保留提示重搜 / A 执行旧计划","CA":"C 只用网络两招 / A 执行旧计划"}
    for pair,name in labels.items():
        n,co=(ratios[k+'_'+pair] for k in ('natural','conditional'))
        lines.append(f"| {name} | {fmt(n['pct'])} | {interval(n['interval'])} | {fmt(co['pct'])} | {interval(co['interval'])} |")
    n,co=ratios['natural_BC'],ratios['conditional_BC']
    lines+=["",f"主比较 B/C 在自然牌序上取得 {n['wtl'][0]} 胜、{n['wtl'][1]} 平、{n['wtl'][2]} 负。四个改选局面分属 {n['changed_families']} 个题族，仅取这四局的自然几何变化为 {fmt(n['changed_pct'])}。每局另抽八个独立于选招的后缀，再取这四局的变化为 {fmt(co['changed_pct'])}。其余预选开局两种做法走相同的动作，对配对差贡献零。",
        "",
        f"按预案计算 log(1+终局分) 的成对差，先平均再指数化，归一到全部 80 个机会并等权计入各题族。条件结果每个机会再等权计八次。对有任意分歧的 {cells['natural_cells']} 个自然后缀和 {cells['conditional_cells']} 个条件后缀实际跑到终局，分数相同或没有干预机会的零差保留在总分母中。区间按集合内家族、家族内开局、条件牌序（适用时）分层重抽 20,000 次。主比较只有四个题族实际改选，区间对其他配卡的适用性有限。这是独立练习实验。完整正分对局的网站口径见下文整局实验。",
        "",
        "其中两个次指标的改选点有仍在牌堆中的插入牌；条件采样保留识别出的两端约束，对中间插入的真实概率仍有不确定性。B/C 的四个改选点都没有标记到这类约束。原始自然后缀沿用裁判发出的真实牌序。[全部逐牌序得分](paired.csv) · [分集合、揭牌、约束与实耗](summary.json)",
        "",
        "## 提示是怎样改变选择的",
        "",
        "| 自然开局 | 提示排名 | B 的最终动作 | C 的最终动作 | B 自然终分 | C 自然终分 | 八后缀 B/C 变化 |",
        "|---|---:|---|---|---:|---:|---:|"]
    catalog=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables')
    def records(filename):
        return [r for line in (catalog/filename).open() if (r:=json.loads(line).get("decoded"))]
    cards={(c['id'],c.get('upgradeCount',0)):c['name'] for c in records("ProduceCard.jsonl")}
    def name(move):
        if move[0]=='end': return '结束回合'
        if move[0]=='play': return cards[(move[1][0],move[1][1])]
        return str(move[1])
    import math
    for d in u['details']:
        if not d['changes_B']:continue
        key=d['key'];rec=read(f"decisions/{key}.json");t=read(f"terminals/{key}/-1.json")['scores']
        differences=[]
        for j in range(8):
            z=read(f"terminals/{key}/{j}.json")['scores']
            differences.append(math.log1p(z['B'])-math.log1p(z['C']))
        change=100*math.expm1(sum(differences)/len(differences))
        lines.append(f"| {key} | {rec['metrics']['B']['hint_rank']} | {name(rec['semantic_actions']['B'])} | {name(rec['semantic_actions']['C'])} | {t['B']:,} | {t['C']:,} | {fmt(change)} |")
    dc=sum(r['D']['cpu'] for r in ts); cc=sum(r['C']['cpu'] for r in ts)
    # On the seven expanded menus A actually executed the off-list hint; invert C/A for the reported contrast.
    only_off_list={}
    for k in ("natural","conditional"):
        subset=ratios[k+"_CA"]["diagnostics"]["outside_top_two_hint"]
        windows=1 if k=="natural" else 8
        assert subset["screens"]==7 and sum(subset["wtl"])==7*windows
        only_off_list[k]={"pct":-100*subset["pct"]/(100+subset["pct"]),"wtl":list(reversed(subset["wtl"]))}

    lines+=["",
        "四次改选里，C 每次都选了原第二名。B 只有一次打了提示动作；另外三次在原第二名被移走后改投网络第一名。",
        "",
        f"这七个额外提名都实际打过。直接执行该提示，再交还同一 FanBudget，与 C 的出牌比较，自然终分几何变化为 {fmt(only_off_list['natural']['pct'])}，胜 / 平 / 负为 {length(only_off_list['natural']['wtl'])}。换成每局八个条件后缀，变化为 {fmt(only_off_list['conditional']['pct'])}，胜 / 平 / 负为 {length(only_off_list['conditional']['wtl'])}。这里仅描述这七处提名，七处的分量相同。",
        "",
        f"据此增加一个**事后对照**，保留原前两名，只在有额外提示时把它作为第三招。利用同一动作在四个相同世界上的已存效用先复算，再在 Mac 上对全部 {len(ts)} 个受影响局面直接跑三候选，两个版本各自完成四个世界。八十个机会中，三候选与 C 实际改选 {u['changed_against_top_two']} 次。七个实际扩展局面的决策 CPU 从 {cc:.2f} 秒增到 {dc:.2f} 秒（{fmt(100*(dc/cc-1))}），此计时不含准备时构建提示。它说明这些提示在当前估值器下没赢过原两招；它们在其他局面或其他估值器下的价值仍是开放问题。[逐候选复算](retention.json) · [三候选直接计时](retention-timing.json)",
        "",
        "## 实际计算量与复核",
        "",
        f"B/C 的 {time['screens']} 次决策分别花费 {time['B']['cpu']:.2f} 和 {time['C']['cpu']:.2f} 个进程 CPU 秒。把提示构建与查询全部计入 B，其总成本差为 {fmt(time['bc_cpu_including_hint_pct'])}。两者各在 {time['B']['full']}/{time['screens']} 和 {time['C']['full']}/{time['screens']} 次完成了四个模拟牌序，超出十秒的分别有 {time['B']['overruns']} 和 {time['C']['overruns']} 次。Mac 与 LAN 工作站分别计入 {s['timing']['mac']['screens']} 和 {s['timing']['lan']['screens']} 个决策。开发集五局面上，四世界重搜约为零起始余额原版 FanBudget 的 5.22 倍 CPU；整局实耗另计。[开发计时](CONTROLLERS.md)",
        "",
        f"原版 rules 67 动态库分别从自然开局重放了全部 {audits['cases']} 条前缀、{audits['terminals']} 份有分歧的判分记录和 {audits['replayed_paths']} 条互异候选续行，核对了 {audits['replayed_tail_moves']:,} 个后续动作与所有终局分数。续行软截止 {cells['tail_soft_cutoffs']} 次，硬超时 {cells['tail_hard_overruns']} 次。[原版裁判回执](stock-audit.json) · [封存代码清单](freeze.json)",
        "",
        "## 另取新题族的整局验证",""]
    if (HERE/"timeout-check/stock-summary.json").exists():
        retry=read("timeout-check/stock-summary.json")
        cells=retry["cells"]
        hard=sum(x["new_overruns"] for x in cells)
        changed=sum(x["previous"]!=x["repeated"] for x in cells)
        paths=sum(sum(not same for same in x["same_moves"]) for x in cells)
        lines[-2:-2]=[f"另外把三个有硬超时的条件牌序放到空闲工作站单独串行复跑，选招与牌序均固定。{len(cells)} 组中有 {changed} 组终分发生变化，{paths} 条轨迹的动作不同，复跑触及硬时限 {hard} 次。采用这些复跑分数时，80 个机会上的条件后缀 B/C 从 {fmt(retry['conditional_BC_pct']['primary'])} 变为 {fmt(retry['conditional_BC_pct']['sensitivity'])}。自然牌序的主比较不受影响。[硬超时复核](timeout-check/stock-summary.json)",""]
    games=read("games/original/summary.json")
    assert games["paired_games"]==19 and games["verified_games"]==57
    lines+=["在另外十个题族、20 副自然新牌序上分别独立从头打。干预组只在 FanBudget 自主选了准备牌后有一次改选机会，此后交还原版。原协议完成 19 对。剩余一副在内部模拟碰到 rules 67 未实现的全力姿态触发效果。下表按完整配对的原始正分计算几何比，各题族等权。", "",
            "| 原协议完整对局 | 相对终分 | 95% 区间 | 胜 / 平 / 负 |","|---|---:|---:|---:|"]
    for k in ('B/F','C/F','B/C'):
        g=games['contrasts'][k]
        lines.append(f"| {k} | {fmt(100*g['ratio_delta'])} | {interval([100*x for x in g['ci']])} | {g['wins']} / {g['ties']} / {g['losses']} |")
    costs=games['costs']
    lines+=["",f"F 指原版 FanBudget。B、C 各触发 {costs['B']['interventions']}、{costs['C']['interventions']} 次。19 对完整局的策略决策 CPU 各为 F {costs['F']['cpu']:.2f} 秒、B {costs['B']['cpu']:.2f} 秒、C {costs['C']['cpu']:.2f} 秒，原版裁判重放全部 {games['verified_moves']:,} 个动作。三个策略从头独立执行，未触发干预的对局也计入。完整结果属于每局最多干预一次的实现。[整局得分](games/original/scores.csv) · [整局计算量和区间](games/original/summary.json) · [整局裁判回放](games/original/stock-replay.json)",""]
    recovery=read("games/with-recovery/summary.json")
    gr=recovery["contrasts"]["B/F"]
    lines += [f"另对异常的牌序做了恢复对照。仅遇到已记录的模拟引擎异常时，三臂各自退回本步最近登记的合法动作，保留该步开始时的预算余额。将补跑与原有完整局合并为 20 对，B/F 为 {fmt(100*gr['ratio_delta'])}，95% 区间 {interval([100*x for x in gr['ci']])}。补跑牌序中两种重搜都在干预时遇到同一内部异常，最后用回退动作拿分。这个分数不能归因于重搜成功。[恢复运行与原版复核](games/with-recovery/summary.json)","",
        "## OpenCode 的实际工作","",
        "OpenCode 的四份研究备忘录核查了历史对照，并识别出值得单测的决策时机。重新从既有收据配对计算，在 23 个画面、184 对牌序上，旧提名首步相对 UINet 首选在纯 UINet、固定续行和条件续行三种公平对照里分别为 −7.28%、−7.18% 和 −7.89%。这项旧数据重算可以复现。它的独立候选是用公共价值惩罚 GNRPA 中依赖隐藏信息的选择，两世界玩具例验证了直觉，在此次 OpenCode 会话里还没有规则 67 的实战成绩。主会话在生成总报告时遇到额度错误。本文的得分来自随后实际执行的新试验。[OpenCode 审计与四份备忘录](opencode-audit.md)","",
        "## English","",
        f"On 80 prespecified natural practice openings, retaining the prior GNRPA hint changed four next actions. Relative to replanning with the two UINet nominees, the family-weighted natural score change was {fmt(n['pct'])}, with a hierarchical 95% interval of {interval(n['interval']).replace(' 至 ',' to ')}. Eight fresh conditional suffixes per disputed screen gave {fmt(co['pct'])}. Adding the hint as a third candidate reproduced the original neural pair’s winner in every case. The separate 20-deal whole-game comparison and policy CPU totals are reported above."]
    (HERE/"RESULTS.md").write_text("\n".join(lines)+"\n")

if __name__=="__main__":main()
