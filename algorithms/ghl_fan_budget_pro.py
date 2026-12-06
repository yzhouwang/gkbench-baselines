"""GKBench entry for the hosted FanBudget Pro policy with deadline-aware public grouping."""
from pathlib import Path
import sys

# GKBench's file:Class loader adds the algorithms directory, even when launched
# from a different working directory. Resolve our runtime relative to this file.
_REPOSITORY = str(Path(__file__).resolve().parents[1])
if _REPOSITORY not in sys.path:
    sys.path.insert(0, _REPOSITORY)

from runtime.s2.policy import S2
from runtime.s2.timed_grouping import grouped_search


class FanBudgetPro(S2):
    name = "ghl-fan-budget-pro"
    title = name
    about = {
        **S2.about, "family": name, "family_name": title,
        "detail": [
            *S2.about["detail"][:2],
            "本轮使用单线程。限时搜索按公开局面分组，原生引擎复用线程工作区、跟踪区域变更、扩大检查点池，并在 Linux 工作站上单独采集和应用编译器运行剖面（PGO）。",
            *S2.about["detail"][2:],
            "This run uses one search thread. Timed search groups public observations. The native engine reuses thread-local workspaces, tracks changed zones and expands the checkpoint pool. Its GCC profile was collected and applied on the Linux workstation.",
        ],
    }

    timed_search = staticmethod(grouped_search)
