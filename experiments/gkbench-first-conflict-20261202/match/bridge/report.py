"""Reconstruct all hybrid trajectories in the stock engine and decompose paired log score."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import fmean

HERE=Path(__file__).resolve().parent
MATCH=HERE.parent
STUDY=MATCH.parent
WS=STUDY.parent
GKMS=Path(os.environ['GKMS_ROOT'])
STOCK=GKMS/'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB']=str(STOCK)
os.environ['UINET_NATIVE_LIB']=str(STOCK)

from gkbench import engine
from gkbench.referee import Referee


def load(path): return json.loads(path.read_bytes())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(rows,numerator,denominator):
    pairs=[(r[numerator],r[denominator]) for r in rows]
    assert all(min(a,b)>0 for a,b in pairs)
    log_mean=fmean(math.log(a/b) for a,b in pairs)
    return dict(geometric=math.expm1(log_mean),log_mean=log_mean,
                wtl=[sum(a>b for a,b in pairs),sum(a==b for a,b in pairs),sum(a<b for a,b in pairs)])


def legs(rows):
    return dict(first_action=compare(rows,'hybrid','base'),later_policy=compare(rows,'first','hybrid'),
                combined=compare(rows,'first','base'))


def main():
    engine.setup()
    assert Path(engine.native()[0].lib._name).resolve()==STOCK.resolve() and engine.provenance()['rules_version']==67
    panel=load(MATCH/'panel.json'); protocol=load(HERE/'protocol.json')
    for name,digest in protocol['inputs'].items(): assert sha(STUDY/name)==digest
    qmap={q['id']:q for q in panel['questions']}
    hybrids={(d['case']['id'],d['case']['slot']):d for p in (HERE/'rows').glob('*.json') if (d:=load(p))}
    assert len(hybrids)==10
    out=[];audits=[]
    for q in panel['questions']:
        for k in (0,1):
            paths={a:MATCH/'receipts/wall'/a/q['id']/f'{k}.json' for a in ('base','first')}
            games={a:load(p) for a,p in paths.items()}
            base,first=games['base'],games['first']
            row=dict(id=q['id'],family=q['family'],specialty=panel['specialties'][q['specialty']],slot=k,seed=q['seeds'][k],
                     base=base['score'],first=first['score'])
            if (q['id'],k) in hybrids:
                h=hybrids[q['id'],k]; c=h['case']; suffix=h['hybrid'];t=c['turn']
                assert h['scope_sha256']==sha(HERE/'protocol.json') and c['fingerprints']=={a:sha(paths[a]) for a in paths}
                assert h['base']==base['score'] and h['first']==first['score']
                assert all(h['baseline_control'][key] for key in ('score','actions','roots_and_bank'))
                actions=[m['action'] for m in base['moves'][:t]]+[c['first']]+suffix['moves']
                assert actions[:t+1]==[m['action'] for m in first['moves'][:t+1]]
                question=WS/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')
                assert sha(question)==q['sha256']
                ref=Referee(load(question),row['seed'])
                for a in actions:
                    assert not ref.finished and tuple(a) in ref.legal()
                    ref.step(a)
                assert ref.finished and ref.score==suffix['score'] and suffix['cutoffs']==0
                audits.append(dict(id=q['id'],slot=k,stock_kernel_sha256=sha(STOCK),legal_actions=len(actions),
                                   terminal_score=ref.score,actions_sha256=hashlib.sha256(json.dumps(actions).encode()).hexdigest()))
                row.update(hybrid=suffix['score'],turn=t,base_action=' '.join(map(str,c['base'])),
                           first_action=' '.join(map(str,c['first'])),post_root_bank=c['bank'])
            else:
                assert [m['action'] for m in base['moves']]==[m['action'] for m in first['moves']]
                assert base['score']==first['score']
                row.update(hybrid=base['score'],turn=None,base_action='',first_action='',post_root_bank=None)
            row.update(log_root=math.log(row['hybrid']/row['base']),log_later=math.log(row['first']/row['hybrid']),
                       log_total=math.log(row['first']/row['base']))
            assert math.isclose(row['log_root']+row['log_later'],row['log_total'],abs_tol=1e-12)
            out.append(row)
    forks=[r for r in out if r['turn'] is not None]
    assert len(out)==24 and len(forks)==len(audits)==10
    all_legs=legs(out); fork_legs=legs(forks)
    assert math.isclose(all_legs['combined']['geometric'], load(MATCH/'summary.json')['paired_geometric'],abs_tol=1e-12)
    summary=dict(all_deals=all_legs,diverged_only=fork_legs,hybrid_cpu_seconds=sum(v['hybrid']['cpu'] for v in hybrids.values()),
                 baseline_controls_reused=sum('reused_fair_control' in d['baseline_control'] for d in hybrids.values()),
                 stock_audits=audits,stock_legal_actions=sum(a['legal_actions'] for a in audits),rows=len(out))
    fair_path=STUDY/'fair/summary.json'
    fair=load(fair_path)
    assert fair['expanded']['complete'] and fair['primary']['complete']
    selected={(v['id'],v['slot']) for v in fair['selected_cases']}
    matched=[r for r in forks if (r['id'],r['slot']) in selected]
    assert len(matched)==len(selected)==8
    selected_root=compare(matched,'hybrid','base')
    fresh=[fair[k]['ratio']/100 for k in ('primary','expanded')]
    summary['same_eight_states']=dict(states=8,true_deal_first_action=selected_root,
                                       fresh_4_per_state=fresh[0],fresh_8_per_state=fresh[1],
                                       fair_summary_sha256=sha(fair_path))
    (HERE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    with (HERE/'scores.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0])); w.writeheader();w.writerows(out)
    pct=lambda x:f'{x:+.2%}'
    lines=['# 原牌序上的首次动作与后续重搜','',
           '观察到整局结果与独立牌序首步试验方向相反后，追加了这项探索性分解。入选全部十局真正发生动作分歧的对局。对每局，走完两臂共同的历史，采用挑战方的第一个不同动作，再把同一个预算余额交给发布版 FanBudget，让它独立走到终局。其余十四局的两条完整动作轨迹相同，两个分量都记为零。','',
           '| 分数比较 | 全部 24 局几何差 | 胜／平／负 | 分歧 10 局几何差 | 胜／平／负 |',
           '|---|---:|---|---:|---|']
    names={'first_action':'只换首步 ÷ 原版','later_policy':'完整挑战方 ÷ 只换首步','combined':'完整挑战方 ÷ 原版'}
    for k,txt in names.items():
        a,b=all_legs[k],fork_legs[k]
        lines.append(f"| {txt} | {pct(a['geometric'])} | {'/'.join(map(str,a['wtl']))} | {pct(b['geometric'])} | {'/'.join(map(str,b['wtl']))} |")
    lines.extend(['','| 题号 | 槽位 | 决策下标 | 原版→挑战方首步 | 原版 | 只换首步 | 完整挑战方 |','|---|---:|---:|---|---:|---:|---:|'])
    for r in forks:
        lines.append(f"| {r['id']} | {r['slot']} | {r['turn']} | {r['base_action']} → {r['first_action']} | {r['base']:,} | {r['hybrid']:,} | {r['first']:,} |")
    lines.extend(['',f"逐局有 log(完整/原版) = log(只换首步/原版) + log(完整/只换首步)。跨 24 局的对应平均对数变化分别为 {all_legs['combined']['log_mean']:.6f}、{all_legs['first_action']['log_mean']:.6f}、{all_legs['later_policy']['log_mean']:.6f}；换算成比值后应相乘。",'',
                  f"十个原牌序的原版续行均逐步复现原比赛动作、根估值、银行余额和终分，其中 {summary['baseline_controls_reused']} 个复核沿用独立牌序实验的凭证。新增混合轨迹由独立 stock 内核核对了 {summary['stock_legal_actions']} 个动作与十个终局。换首步后的续行使用每项固定的原生工作预算、两线程，公开观测与打乱隐藏信息的接口一致。原整局两臂均零软硬截止，新增固定工作续行也全数完成。",'',
                  f"只取独立牌序实验使用的同八个分歧局面，每个局面等权，原牌序的首步相对原版为 {pct(selected_root['geometric'])}；相同局面换成每个四条、八条新条件牌序后分别为 {pct(fresh[0])} 和 {pct(fresh[1])}。这八个局面、同一后备策略的差别直接反映牌序取样改变。每个局面仅有一个原牌序，不能以此归因于特定形式的搜索过拟合。参见 [条件抽牌续局](../../fair/RESULTS.md)。",'',
                  '三个分数衡量的是同一个已发生牌序上的三种执行规则。后续重搜分量包括第一次换动作后所有下游策略与游戏状态的交互；真实牌序上的分解无法估计这一步换到其他未知牌序后的期望收益。全程表 [scores.csv](scores.csv) 和原生回放凭证 [summary.json](summary.json)。','',
                  '## English','',f"Across these 24 realized practice deals, replacing only the first divergent action changed the score ratio by {pct(all_legs['first_action']['geometric'])}. Keeping the challenger active for subsequent decisions contributed a further multiplicative {pct(all_legs['later_policy']['geometric'])}. This decomposition was requested after inspecting the end-to-end and independent continuation results."])
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(all_legs),flush=True)


if __name__=='__main__':
    main()
