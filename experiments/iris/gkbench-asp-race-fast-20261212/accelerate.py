"""A rollout-only CPU path. Public root, normal Cross and wl2 are unchanged."""
import time
import numpy as np
import torch
from torch.nn import functional as F
from play import Early,C
from public_dict import public_screen
from rls.grouped_rollout import GroupedRunner

class SpeedNet:
    def __init__(self, net, quant=True, guard=.20):
        self.base=net
        self.enc, self.model=net.enc, net.model
        self.quant, self.guard=quant, guard
        self.n=self.rescored=self.disagreements=0
        self.packed={}
        with torch.no_grad():
            model=self.model
            bits=((torch.arange(1<<model.rel_bits)[:,None] >> torch.arange(model.rel_bits)) & 1).float()
            self.rel0,self.rel1=bits @ model.rel[0],bits @ model.rel[1]
            if quant:
                torch.backends.quantized.engine="onednn"
                for layer in model.encoder.layers:
                    a=layer.self_attn
                    self.pack(a.in_proj_weight,a.in_proj_bias)
                    for m in (a.out_proj, layer.linear1, layer.linear2):
                        self.pack(m.weight,m.bias)

    def pack(self,w,b):
        s=w.abs().amax(dim=1).clamp_min(1e-8)/127
        q=torch.quantize_per_channel(w,s,torch.zeros(len(s),dtype=torch.long),0,torch.qint8)
        self.packed[id(w)]=torch.ops.quantized.linear_prepack(q,b)

    def linear(self,x,w,b):
        if not self.quant:
            return F.linear(x,w,b)
        return torch.ops.quantized.linear_dynamic(x,self.packed[id(w)])

    def bias(self,t,prefix):
        # Precompute contributions of every relation bit mask. Both directions are needed.
        pair=self.rel0[t]+self.rel1[t.transpose(1,2)]
        n,l,_,heads=pair.shape
        out=pair.new_zeros((n,heads,l+prefix,l+prefix))
        out[:,:,prefix:,prefix:]=pair.permute(0,3,1,2)
        return out

    def forward(self,samples):
        # Racing consumes only the legal argmax, never this batch's value predictions.
        if len(samples)<3:
            return self.base.forward(samples)
        self.n+=len(samples)
        logits,value=self.quick(samples)
        if logits.shape[1]>1:
            top=np.partition(logits,-2,axis=1)[:,-2:]
            tight=np.flatnonzero(top[:,1]-top[:,0]<=self.guard)
            if len(tight):
                self.rescored+=len(tight)
                exact,_=C.G.Net.forward(self.base,[samples[i] for i in tight])
                self.disagreements+=int((exact.argmax(1)!=logits[tight].argmax(1)).sum())
                logits[tight,:exact.shape[1]]=exact
        return logits,value

    def quick(self, samples):
        from uinet.encode2 import collate
        model=self.model
        with torch.inference_mode():
            batch = {k: torch.as_tensor(v) for k, v in collate(samples, None, gather=False).items()}
            kind = batch["t_kind"]
            status = batch["st_kind"]
            action = batch["a_tok"]
            n = action.shape[0]
            prefix = 2 + status.shape[1]
            global_token = model.g_num(batch["g_num"])
            for i, embedding in enumerate(model.g_emb):
                global_token = global_token + embedding(batch["g_cat"][:, i])
            global_token = (global_token + model.type_emb.weight[0]).unsqueeze(1)
            end = (model.end_tok + model.type_emb.weight[1]).view(1, 1, -1).expand(n, 1, -1)
            statuses = model.status_emb(status) + model.status_num(batch["st_num"]) + model.type_emb.weight[2]
            things = self.base._static()[batch["t_idx"]] + model.ext(batch["t_ext"]) + model.kind_emb(kind)
            x = torch.cat((global_token, end, statuses, things + model.type_emb.weight[3]), dim=1)
            pad = torch.cat((torch.zeros(n, 2, dtype=torch.bool), status == 0, kind == 0), dim=1)
            bias = self.bias(batch["t_rel"], prefix)
            bias = (bias + torch.zeros_like(pad, dtype=x.dtype).masked_fill(pad, -torch.inf)[:, None, None, :]).contiguous()
            action_pos = torch.where(action >= 0, action + prefix, (action == -1).long())
            keep = action_pos
            heads = model.heads
            width = x.size(-1)
            layers = model.encoder.layers
            for i, layer in enumerate(layers):
                y = layer.norm1(x)
                attn = layer.self_attn
                qkv = self.linear(y, attn.in_proj_weight, attn.in_proj_bias)
                q, k, v = (t.reshape(n, -1, heads, width // heads).transpose(1, 2)
                           for t in qkv.chunk(3, dim=-1))
                if i == len(layers) - 1:
                    # Every public token remains a key and value. Keep query and
                    # residual rows for the legal action slots.
                    q = q.gather(2, keep[:, None, :, None].expand(-1, heads, -1, q.size(-1)))
                    x = x.gather(1, keep[:, :, None].expand(-1, -1, width))
                    bias = bias.gather(2, keep[:, None, :, None].expand(-1, heads, -1, bias.size(-1)))
                z = F.scaled_dot_product_attention(q, k, v, attn_mask=bias, dropout_p=0.0)
                x = x + self.linear(z.transpose(1, 2).reshape(n, -1, width),attn.out_proj.weight,attn.out_proj.bias)
                x = x + self.linear(F.gelu(self.linear(layer.norm2(x),layer.linear1.weight,layer.linear1.bias)),layer.linear2.weight,layer.linear2.bias)
            h = model.norm(x)
            logits = model.logit(h).squeeze(-1).masked_fill(action == -2, -1e9)
            value = torch.zeros(n,5)
            return logits.numpy(), value.numpy()


class OutOfTime(Exception):
    pass

class RaceRunner(GroupedRunner):
    def observation(self,battle):
        obs=public_screen(battle.session)
        obs["exam"]={**battle.exam,**obs["exam"]}
        obs["played"]=list(battle.played)
        return obs

    def forward(self,obs_list):
        # Check the reserve again inside the long calls near expiry.
        if self.deadline is None or self.deadline-time.monotonic()>1.2:
            return super().forward(obs_list)
        logits,values=[],[]
        for lo in range(0,len(obs_list),8):
            if time.monotonic()>=self.deadline:
                raise OutOfTime()
            z,v=super().forward(obs_list[lo:lo+8])
            logits.extend(z)
            values.extend(v)
        return logits,values

    def trim(self):
        if len(self.net.enc.table.rows)>self.max_rows:
            self.net.enc.table.reset()
            self.net.base._emb=None
    def to_end(self, lines):
        if self.block==0:
            self.limit=None
            self.deadline=self.stop
        self.block+=1
        try:
            super().to_end(lines)
        except OutOfTime:
            self.cut=self.cut_clock=True
        if self.block==1:
            self.first_width=len(lines)//8
            self.first_seconds=time.monotonic()-self.started
            self.first_evals=self.evals-self.start_n-1
            self.ended=sum(ln.x.finished and not ln.bad and not ln.over for ln in lines)
            self.full=self.ended==len(lines) and not self.cut
        self.limit=self.bound
        self.deadline=self.later

class Faster(Early):
    def setup(self,quant=True,guard=.20):
        self.fast=RaceRunner(SpeedNet(self.net,quant,guard),48)
        return self
    def race_decide(self,b,legal,obs,tl):
        normal=self.runner
        fast=self.fast
        fast.block=0
        fast.started=time.monotonic()
        fast.stop=fast.started+9.30
        fast.start_n=fast.evals
        fast.cache.clear()
        fast.bound=fast.evals+1+int(self.race.hard*self.race.cap_evals)
        fast.later=time.monotonic()+self.cfg.soft
        self.runner=fast
        try:
            return super().race_decide(b,legal,obs,tl)
        finally:
            self.runner=normal


    def decide(self,b,legal):
        a,meta=super().decide(b,legal)
        if meta.get("race"):
            r=self.fast
            expected=min(len(legal),6,700//(8*4*meta["tl"]))
            assert r.first_width==expected and r.full==(meta["w"]>=8)
            self.events[-1].update(roots=expected,first_wall=r.first_seconds,first_evals=r.first_evals,
                                   finished_lines=r.ended)
        return a,meta
