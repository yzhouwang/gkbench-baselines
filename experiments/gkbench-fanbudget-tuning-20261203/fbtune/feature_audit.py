"""Audit of the core's card-feature cache (plan review P0-3): is the prior table a function of the call's inputs alone?

The native prior table resolves each master card row's weight through a coarse card feature, cached process-wide
per (card id, upgrade count). The cache is filled first from the cards of the round being searched (zone order), then
from plain master rows. A decision-cache hit skips that filling, so a later call could meet a different cache than an
uncached run would. That cannot change any table if, for every key, the feature computed from any live card equals
the one computed from the plain row: then every value the cache can hold is the plain row's, and a missing key is
computed from the plain row too.

With FBTUNE_FEATURE_AUDIT=<dir> set, play.py's workers wrap the feature function. For every distinct live card (by
its content) it computes, on private copies and with an empty cache, the live feature and the plain-row feature of
the same key, counts mismatches, and returns the value the frozen code returns (nothing it computes is used). Each
worker writes <dir>/<pid>.json after every game. `feature_audit.py summary DIR` adds them up.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from pathlib import Path

_A = dict(checked=0, distinct=0, mismatches=0, plain_errors=0, examples=[])
_SEEN: set = set()


def install(out_dir: str):
    from <engine package>.scenario import policy_search as PS
    if getattr(PS._card_feature, "_fbtune_audit", False):
        return
    orig = PS._card_feature

    def plain_row(card):
        upg = card.get("current_upgrade_count", 0)
        return {"produce_card_id": card["produce_card_id"], "base_upgrade_count": upg, "current_upgrade_count": upg,
                "temporary_upgrade_count": 0, "support_upgrade_ids": [], "is_end_turn_lost": False}

    def wrapped(node, card):
        value = orig(node, card)
        _A["checked"] += 1
        sig = hashlib.sha256(json.dumps(card, sort_keys=True, default=str).encode()).hexdigest()
        if sig in _SEEN:
            return value
        _SEEN.add(sig)
        _A["distinct"] += 1
        saved = PS._FEATURE_CACHE
        try:
            PS._FEATURE_CACHE = {}
            live = orig(node, copy.deepcopy(card))
            PS._FEATURE_CACHE = {}
            try:
                plain = orig(node, plain_row(card))
            except Exception:       # noqa: BLE001  (prior_table then uses None for the row)
                plain = None
                _A["plain_errors"] += 1
        finally:
            PS._FEATURE_CACHE = saved
        if live != plain:
            _A["mismatches"] += 1
            if len(_A["examples"]) < 20:
                _A["examples"].append(dict(key=[card["produce_card_id"], card.get("current_upgrade_count", 0)],
                                           live=live, plain=plain, returned=value))
        return value

    wrapped._fbtune_audit = True
    PS._card_feature = wrapped
    _A["dir"] = out_dir


def dump():
    if "dir" in _A:
        d = {k: v for k, v in _A.items() if k != "dir"}
        Path(_A["dir"], f"{os.getpid()}.json").write_text(json.dumps(d) + "\n")


def summary(directory):
    tot = dict(workers=0, checked=0, distinct=0, mismatches=0, plain_errors=0, examples=[])
    for p in sorted(Path(directory).glob("*.json")):
        d = json.loads(p.read_text())
        tot["workers"] += 1
        for k in ("checked", "distinct", "mismatches", "plain_errors"):
            tot[k] += d[k]
        tot["examples"] += d["examples"][: max(0, 20 - len(tot["examples"]))]
    return tot


if __name__ == "__main__":
    print(json.dumps(summary(sys.argv[2]), indent=1))
