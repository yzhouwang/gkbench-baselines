"""Verify the forced public fallback, common-root parity, and paired score decomposition."""
import csv
import json
import math
from pathlib import Path
import sys
from collections import Counter
import os

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run
import importlib.util
report_spec=importlib.util.spec_from_file_location("public_match_stats",HERE.parent/"report.py")
report=importlib.util.module_from_spec(report_spec)
report_spec.loader.exec_module(report)
from run_root import freeze
from gkbench import engine
from gkbench.referee import Referee
from ghl_uinet_prior import PublicPolicy

def phase(m):
    if m.get('committed_followups'):return 'suffix'
    if m.get('planning_decisions'):return 'root'
    return 'forced'

def main():
    engine.setup()
    stock=Path(engine.native()[0].lib._name).resolve()
    assert stock.name=='libgkmscore.dylib' and engine.provenance()['rules_version']==67
    manifest=run.runner.sha(freeze())
    old=PublicPolicy(threads=1)
    qa=Counter()
    rows=[];audits=[];roots=[]
    for q in report.PLAN['questions']:
        config=run.read(run.runner.P3/'questions'/f"{q['id']}.json")
        for slot,seed in enumerate(q['seeds']):
            name=Path(q['id'])/f'{slot}.json'
            path=HERE/'receipts/wall/root_only'/name
            doc=run.read(path)
            full=run.read(HERE.parent/'receipts/wall/old_plan'/name)
            bare=run.read(HERE.parent/'receipts/wall/old'/name)
            assert doc['seed']==full['seed']==bare['seed']==seed and doc['policy_manifest_sha256']==manifest
            assert doc['scope_sha256']==full['scope_sha256']==bare['scope_sha256']==run.PANEL_SHA
            assert doc['host']==full['host']==bare['host'] and doc['kernel_sha256']==full['kernel_sha256']
            assert doc['arm']=='root_only' and doc['threads']==2 and doc['replay_verified'] and doc['finished']
            ref=Referee(config,seed)
            first_difference=None
            first_root=False
            countdown=0
            common_roots=0
            for i,move in enumerate(doc['moves']):
                meta=move['metrics']
                a=tuple(move['action'])
                where=phase(meta)
                assert a in ref.legal() and not ref.finished
                if countdown>0:
                    assert where=='suffix'
                    obs=ref.obs()
                    prob=old.probabilities(obs)
                    best=max(range(len(prob)),key=prob.__getitem__)
                    assert a==tuple(obs['legal'][best])
                    qa['greedy_suffix_checks']+=1
                    countdown-=1
                elif len(ref.legal())>1:
                    assert where=='root'
                    countdown=2
                else:
                    assert where=='forced'
                if first_difference is None:
                    original=full['moves'][i]
                    om=original['metrics']
                    assert where==phase(om)
                    if where=='root':
                        assert a==tuple(original['action'])
                        agreed=['native_expansions','native_searches','complete_comparisons','selected_plan','selected_plan_rules',
                                'root_changed','selected_root_rank','cutoff','validation_rollout_steps','validation_terminal_rollouts',
                                'validation_policy_evaluations','validation_option_hits','validation_post_draw_hits']
                        assert all(meta.get(k)==om.get(k) for k in agreed),(q['id'],slot,i)
                        common_roots+=1
                        qa['common_root_action_and_counters']+=1
                        if not first_root:
                            qa['first_root_action_and_counters']+=1
                            first_root=True
                    if a!=tuple(original['action']):
                        first_difference=(i,where,a,original['action'])
                        qa['first_difference_'+where]+=1
                ref.step(a)
            assert ref.finished and ref.score==doc['score']
            if first_difference is None:
                assert len(doc['moves'])==len(full['moves']) and doc['score']==full['score']
                qa['identical_action_trajectory']+=1
            qa['stock_steps']+=ref.decisions
            qa['stock_games']+=1
            roots.append(doc)
            rows.append(dict(question=q['id'],specialty=q['specialty'],family=q['family'],slot=slot,seed=seed,
                             host=doc['host'],old=bare['score'],root_only=doc['score'],old_plan=full['score']))
            audits.append(dict(question=q['id'],slot=slot,seed=seed,sha=run.runner.sha(path),score=ref.score,steps=ref.decisions,
                               common_roots=common_roots,first_difference=first_difference))
    contrasts=[report.stats(rows,a,b) for a,b in [('root_only','old'),('old_plan','root_only'),('old_plan','old')]]
    for row in rows:
        assert min(row[a] for a in ('old','root_only','old_plan'))>0
        lhs=math.log(row['old_plan']/row['old'])
        assert abs(lhs-math.log(row['old_plan']/row['root_only'])-math.log(row['root_only']/row['old']))<1e-12
    c=report.costs(roots)
    summary=dict(effects=contrasts,validation=dict(qa),root_only_cost=c,stock_kernel=run.runner.sha(stock),audits=audits)
    run.ORIGINAL_WRITE(HERE/'summary.json',summary)
    with (HERE/'scores.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=['# 根动作与执行后续规则的分解 / Root and suffix intervention','',
           '五臂比赛结束、看到完整规划的得分下降后追加这一实验。对相同的 HIF 12 个家族、48 个牌序，新的对照组仍按原规划器评估和选择完整计划；真正出牌时只执行计划的第一步，之后两个决策固定使用原始公开 UINet。下一次重搜以自身实际局面为准。每组和主实验使用同一机器与截止时间。','',
           '| 比较 | 几何比分变化 | 家族及牌序 95% 区间 | 胜／平／负 |','|---|---:|---:|---:|']
    names=['规划器选根＋贪心续行 / 全程贪心','完整规划 / 规划器选根＋贪心续行','完整规划 / 全程贪心']
    for label,e in zip(names,contrasts):
        lo,hi=e['nested_ci']
        lines.append(f"| {label} | {e['geometric']:+.2f}% | {lo:+.2f}% 至 {hi:+.2f}% | {'／'.join(map(str,e['wtl']))} |")
    lines+=['','同一牌序的两段比分相乘得到整局比分。第一段包含用少量验证牌序选根，并用贪心执行后续；第二段包含执行条件规则及随后重搜时到达不同状态的交互。两组都保留同样的规划周期。','',
            f"首个搜索根动作、所选计划信息及验证计数在 {qa['first_root_action_and_counters']}/48 局相符，共同历史上全部 {qa['common_root_action_and_counters']} 个搜索根逐项相符。{qa['first_difference_suffix']} 局首次分歧发生在执行后续规则，{qa['identical_action_trajectory']} 局完整动作轨迹相同。 stock 裁判复现 {qa['stock_games']} 局和 {qa['stock_steps']:,} 个动作，{qa['greedy_suffix_checks']:,} 个后续动作另由原发布版 UINet 逐项核对。",'',
            f"新对照累计进程 CPU {c['counters']['policy_cpu_seconds']:.1f} 秒，累计决策墙钟 {c['sum_wall']:.1f} 秒，软／硬截止 {c['counters'].get('cutoff',0)}/{c['counters'].get('hard_timeout',0)}。每个题族四个牌序；区间与主报告使用相同的 20,000 次按专精分层的配对家族、牌序重抽。",'',
            '## English','',f"All 48 new control games retained the complete planner for root selection and used released UINet on both real follow-up decisions. The geometric score change was {contrasts[0]['geometric']:+.2f}% for roots relative to continuous greedy play, and {contrasts[1]['geometric']:+.2f}% for executing the original planned suffix relative to this root-only policy. This decomposition is exploratory.",'',
            '[完整分数](scores.csv) · [裁判和首分歧凭证](summary.json) · [追加方案](PROTOCOL.md)','']
    (HERE/'RESULTS.md').write_text('\n'.join(lines))
    print(json.dumps({'validation':dict(qa),'eff':[e['geometric'] for e in contrasts],'cost':c['counters']['policy_cpu_seconds']}))

if __name__=='__main__':
    main()
