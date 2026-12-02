"""Frozen all-plan public exam text for the GHL 2B choice head, using rules-67 printed cards."""
from collections import Counter
from functools import lru_cache
import html
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gkbench-submission-20261115/algorithms"))
from ghl_models import SystemOneClient

VERSION = "gkbench-public-printed-v1.1"
MODEL = os.environ.get("GK2B_MODEL", "ckpt-v3-2b")


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def printed(row):
    fragments = (x.get("text", "") for x in row.get("produceDescriptions", []))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", "".join(fragments))).split())


@lru_cache(maxsize=1)
def tables():
    from gkbench.engine import MASTER_DIR
    data = {}
    for name in ("ProduceCard", "ProduceDrink", "ProduceItem", "ProduceCardGrowEffect",
                 "ProduceCardCustomize", "ProduceExamStatusEnchant"):
        rows = {}
        with (MASTER_DIR / (name + ".jsonl")).open() as f:
            for line in f:
                r = json.loads(line)["decoded"]
                key = r["id"]
                if name == "ProduceCard":
                    key = (key, r.get("upgradeCount", 0))
                if name == "ProduceCardCustomize":
                    key = (key, r["customizeCount"])
                rows[key] = r
        data[name] = rows
    return data


def card(spec, detail=False):
    t = tables()
    r = t["ProduceCard"][(spec["id"], spec["u"])]
    text = r["name"]
    grows = list(spec.get("g", ()))
    for key, count in spec.get("c", ()):
        grows.extend(t["ProduceCardCustomize"][(key, count)].get("produceCardGrowEffectIds", ()))
    def growth(g):
        row = t["ProduceCardGrowEffect"].get(g, {})
        kind = row.get("effectType", {}).get("name", "").removeprefix("PRODUCE_CARD_GROW_EFFECT_TYPE_")
        return f"{kind} {row.get('value', 0)}" if kind else g
    if detail:
        text += " " + printed(r)
    if grows:
        text += " [" + grouped(sorted(growth(g) for g in grows)) + "]"
    return text


def grouped(values):
    return ", ".join(k if n == 1 else f"{k} ×{n}" for k, n in Counter(values).items()) or "none"


def prompt(obs, loadout=None):
    if obs["v"] != "uiobs.v2":
        raise ValueError("requires rules-67 public UIObs")
    t = tables()
    ex, n = obs["exam"], obs["num"]
    lines = [f"Gakumas {ex['produce']} {ex['step']}. Decision: battle. Idol {ex['idol']}.",
             f"Exam: turn {ex['turn']}/{ex['limit']}, score {n['score']}; stamina {n['stamina']}/{n['max_stamina']}; block {n['block']}; card uses left {n['playable']}; plays this turn {n['plays']}.",
             f"Plan {ex['plan']}; stance {compact(obs['stance'])}; turn types {compact(ex['types'])} (1 Vo, 2 Da, 3 Vi); multipliers per thousand {compact(ex['permil'])}; criteria {compact(ex['crit'])}.",
             f"Buffs [kind,value,turns left]: {compact(obs['status'])}.",
             "Hand: " + ", ".join(f"{i}: {card(c)}" for i,c in enumerate(obs['hand']))]
    for key, title in (("deck", "Draw pile unordered"), ("grave", "Discard"), ("hold", "Held"), ("lost", "Removed"), ("played", "Played this turn")):
        lines.append(title + ": " + grouped(card(c) for c in obs[key]))
    drinks = [t["ProduceDrink"][d] for d in obs["drinks"]]
    lines.append("Drinks: " + grouped(d["name"] for d in drinks))
    items = (loadout or {}).get("produce_item_ids", ())
    lines.append("P-items: " + grouped(t["ProduceItem"].get(i, {}).get("name", i) for i in items))
    if obs["ench"]:
        def enchant(e):
            k, uses, turns = e
            return (printed(t["ProduceExamStatusEnchant"].get(k, {})) or k) + f" [{uses},{turns}]"
        lines.append("Active effects [uses,turns; -1 unlimited]: " + grouped(enchant(e) for e in obs["ench"]))
    for k in ("timers","costs","pcount"):
        if obs[k]:
            lines.append(k + ": " + compact(obs[k]))
    options = []
    for index, action in enumerate(obs["legal"], 1):
        if action[0] == "play":
            text = "play " + card(obs["hand"][action[1]], True)
        elif action[0] == "drink":
            d = drinks[action[1]]
            text = "use drink " + d["name"] + " " + printed(d)
        elif tuple(action) == ("end",):
            text = "end turn"
        else:
            raise ValueError(f"Unknown public action {action}")
        options.append((str(index), text))
    return dict(state="\n".join(lines), instructions="Exam battle in a Gakumas standalone examination. Which choice makes this exam end with the highest score?", options=options)


@lru_cache(maxsize=1)
def client():
    url = os.environ["GK2B_URL"]
    c = SystemOneClient(url, MODEL, "Qwen/Qwen3.5-2B-Base", timeout=90.0)
    c.check_identity()
    return c


def choose(obs, loadout=None):
    legal = obs["legal"]
    if len(legal) == 1:
        return tuple(legal[0]), dict(forced=True, fallback=False, probabilities={"1": 1})
    pick, meta = client().ask(prompt(obs, loadout))
    return tuple(legal[int(pick)-1]), dict(meta, choice=pick, prompt_version=VERSION)
