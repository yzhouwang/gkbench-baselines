"""Games and network calls shared by the benchmark, the actors and the evaluators.

A game is the judge's own battle: the SDK referee builds ``uinet.env.Battle`` from the expanded question and the
seed, and so does ``battle`` here (same loadout document, same engine, same rules); the referee's per-step
bookkeeping (numbers before and after, the event log) is left out. ``check_same_as_referee`` plays a game both ways.

Nothing here reads the hidden state for the actor: ``Battle.obs()`` is the public screen. ``draw_order`` reads the
draw pile's true order for the training-only critic and is never called on the acting path.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

QUESTIONS = Path(os.environ.get("PRL_QUESTIONS", "."))
# A second folder for questions outside the 12-01 catalogue (the board's community sets, PLAN.md section 38):
# looked at only when the first folder has no such file.
EXTRA = Path(os.environ["PRL_QUESTIONS_EXTRA"]) if os.environ.get("PRL_QUESTIONS_EXTRA") else None
_Q: dict = {}
_S: dict = {}


def setup():
    """Load the rules-67 engine once per process; the trainer package (uinet) becomes importable."""
    if "engine" in _S:
        return _S["engine"]
    from gkbench import engine
    engine.setup()
    if engine.provenance()["rules_version"] != 67:
        raise ValueError("rules 67 required")
    _S["engine"] = engine
    return engine


def question(qid: str) -> dict:
    q = _Q.get(qid)
    if q is None:
        f = QUESTIONS / f"{qid}.json"
        if EXTRA is not None and not f.exists():
            f = EXTRA / f"{qid}.json"
        q = _Q[qid] = json.loads(f.read_bytes())
    return q


def loadout(qid: str) -> dict:
    """The public loadout document of a question, as the referee builds it (no seed)."""
    key = ("lo", qid)
    lo = _Q.get(key)
    if lo is None:
        setup()
        from gkbench.save import expand_loadout
        lo = _Q[key] = {k: v for k, v in expand_loadout(question(qid)).items()
                        if not k.startswith("_") and k != "source"}
    return lo


def _memo_rival_rows():
    """Building an audition game, the engine's scenario code reads and parses one master table of 12,800 rows to
    count the round's rivals: two thirds of the cost of a new game (profiled 12-08). The function is pure in its
    two arguments, and its one caller only reads the result, so the answer is kept per (master folder, group) and
    handed out as a copy. PRL_NO_MEMO=1 turns this off. Checked: the same scores and move lists with and without."""
    if _S.get("memo") or os.environ.get("PRL_NO_MEMO"):
        return
    import copy
    import sys
    mod = next((m for m in list(sys.modules.values())
                if str(getattr(m, "__file__", "") or "").replace(os.sep, "/").endswith("/scenario/hif.py")
                and hasattr(m, "npc_count")), None)
    if mod is None:                                # not imported yet: the first game of a process builds unpatched
        return
    orig, kept = mod.npc_count, {}

    def npc_count(master_dir, npc_group_id):
        key = (str(master_dir), npc_group_id)
        hit = kept.get(key)
        if hit is None:
            hit = kept[key] = orig(master_dir, npc_group_id)
        return hit[0], copy.deepcopy(hit[1])

    mod.npc_count = npc_count
    _S["memo"] = True


def battle(qid: str, seed: int):
    setup()
    from uinet.env import Battle
    _memo_rival_rows()
    lo = dict(loadout(qid))
    lo["seed"] = int(seed)
    return Battle(lo)


def card_key(c) -> tuple:
    from uinet.feat2 import card_key as ck
    return ck(c)


def draw_order(b) -> list:
    """TRAINING-ONLY, hidden state: the draw pile's cards as UIObs card specs, next card to be drawn first."""
    from uinet.uiobs import card_spec
    pile = list(b.session.deck.deck)
    return [card_spec(c) for c in pile]


class Net:
    """One network member in PyTorch on CPU or a GPU, called on compact samples of an Encoder2.

    forward(samples) -> (logits [B, A] numpy, value quantiles [B, 5] numpy). The things' static embeddings are kept
    per table row for the current weights (``static``: what a card, drink or lasting effect is), so a decision costs
    the sequence encoder only. ``load`` swaps the weights and drops the cache.
    """

    def __init__(self, ckpt, device="cpu", cache=True):
        import torch
        setup()
        from uinet.model import from_checkpoint
        from uinet.spec import encoder
        self.torch = torch
        self.device = device
        ck = torch.load(ckpt, map_location="cpu", weights_only=False) if isinstance(ckpt, (str, Path)) else ckpt
        self.model = from_checkpoint(ck).to(device).eval()
        self.enc = encoder("v2")
        self.cache = cache
        self._emb = None          # [rows, d] static embeddings of table rows 0..n-1
        self.max_rows = 60000
        self.static_chunk = 2048

    def load(self, state_dict):
        self.model.load_state_dict(state_dict)
        self.model.eval()
        self._emb = None

    def compact(self, obs):
        if len(self.enc.table.rows) > self.max_rows:      # bound the memoised rows (cards that grow add rows)
            self.enc.table.reset()
            self._emb = None
        return self.enc.compact(obs)

    def _static(self):
        torch = self.torch
        rows = self.enc.table.rows
        n = len(rows)
        have = 0 if self._emb is None else self._emb.shape[0]
        if have < n:
            parts = [] if self._emb is None else [self._emb]
            for lo in range(have, n, self.static_chunk):   # in pieces: thousands of rows at once (new weights with
                new = [rows[i] for i in range(lo, min(n, lo + self.static_chunk))]    # a full table) cost gigabytes
                tc = torch.as_tensor(np.stack([r[0] for r in new]).astype(np.int64), device=self.device)
                tn = torch.as_tensor(np.stack([r[1] for r in new]), device=self.device)
                sc = torch.as_tensor(np.stack([r[2] for r in new]).astype(np.int64), device=self.device)
                sn = torch.as_tensor(np.stack([r[3] for r in new]).astype(np.float32), device=self.device)
                e = self.model.static(tc, tn, sc, sn)
                if lo == 0:
                    e[0] = 0.0                             # row 0 is padding; its token is masked anyway
                parts.append(e)
            self._emb = parts[0] if len(parts) == 1 else torch.cat(parts, 0)
        return self._emb

    def forward(self, samples):
        torch = self.torch
        from uinet.encode2 import collate
        m = self.model
        with torch.inference_mode():
            if self.cache:
                b = collate(samples, None, gather=False)
                emb = self._static()
                t = {k: torch.as_tensor(v, device=self.device) for k, v in b.items()}
                th = emb[t["t_idx"]] + m.ext(t["t_ext"]) + m.kind_emb(t["t_kind"])
                logit, _adv, value = m._rest(t["g_num"], t["g_cat"], t["st_kind"], t["st_num"], t["t_kind"], th,
                                             t["a_tok"], t["t_rel"])
            else:
                from uinet.model import to_torch
                logit, _adv, value = m(*to_torch(collate(samples, self.enc.table), self.device))
        return logit.float().cpu().numpy(), value.float().cpu().numpy()


class OnnxNet:
    """The same member as an ONNX file on CPU (the path the board entry's proposer runs)."""

    def __init__(self, path, threads=1):
        import onnxruntime as ort
        setup()
        from uinet.spec import encoder
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
        self.inputs = [i.name for i in self.sess.get_inputs()]
        self.enc = encoder("v2")

    def compact(self, obs):
        if len(self.enc.table.rows) > 60000:
            self.enc.table.reset()
        return self.enc.compact(obs)

    def forward(self, samples):
        from uinet.encode2 import collate
        b = collate(samples, self.enc.table)
        logit, value = self.sess.run(["logit", "value"], {k: b[k] for k in self.inputs})
        return logit, value


def greedy_index(logits_row, legal):
    """The top move, ties to the lower legal tuple (the proposer's rule in the board entry)."""
    n = len(legal)
    return min(range(n), key=lambda i: (-float(logits_row[i]), tuple(legal[i])))


def check_same_as_referee(qid, seed, net):
    """Greedy play of one deal through the SDK referee and through ``battle``: same screens, moves and score."""
    from gkbench.referee import Referee
    r = Referee(question(qid), int(seed))
    b = battle(qid, seed)
    n = 0
    while not r.finished:
        if b.finished:
            return False, n
        o1 = r.obs()
        o1.pop("i", None)
        o2 = b.obs()
        l1, l2 = r.legal(), [tuple(a) for a in b.legal()]
        if o1 != o2 or l1 != l2:
            return False, n
        if len(l1) == 1:
            a = l1[0]
        else:
            lg, _v = net.forward([net.compact(o2)])
            a = l1[greedy_index(lg[0], l1)]
        r.step(a)
        b.step(a)
        n += 1
    return bool(b.finished and int(r.score) == int(b.score)), n
