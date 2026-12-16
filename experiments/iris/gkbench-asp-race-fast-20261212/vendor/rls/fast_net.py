"""CPU inference for Cross: only action and global tokens need the final layer's outputs."""
import numpy as np
import torch
from torch.nn import functional as F

from rls.core import G


class FastCrossNet(G.Net):
    def forward(self, samples):
        from uinet.encode2 import collate

        model = self.model
        if self.device != "cpu" or not self.cache or not model.rel_bits:
            return super().forward(samples)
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
            things = self._static()[batch["t_idx"]] + model.ext(batch["t_ext"]) + model.kind_emb(kind)
            x = torch.cat((global_token, end, statuses, things + model.type_emb.weight[3]), dim=1)
            pad = torch.cat((torch.zeros(n, 2, dtype=torch.bool), status == 0, kind == 0), dim=1)
            bias = model._bias(batch["t_rel"], prefix, x.dtype)
            bias = (bias + torch.zeros_like(pad, dtype=x.dtype).masked_fill(pad, -torch.inf)[:, None, None, :]).contiguous()
            action_pos = torch.where(action >= 0, action + prefix, (action == -1).long())
            keep = torch.cat((torch.zeros(n, 1, dtype=torch.long), action_pos), dim=1)
            heads = model.heads
            width = x.size(-1)
            layers = model.encoder.layers
            for i, layer in enumerate(layers):
                y = layer.norm1(x)
                attn = layer.self_attn
                qkv = F.linear(y, attn.in_proj_weight, attn.in_proj_bias)
                q, k, v = (t.reshape(n, -1, heads, width // heads).transpose(1, 2)
                           for t in qkv.chunk(3, dim=-1))
                if i == len(layers) - 1:
                    # Every public token remains a key and value. Keep query and
                    # residual rows for the global token and legal action slots.
                    q = q.gather(2, keep[:, None, :, None].expand(-1, heads, -1, q.size(-1)))
                    x = x.gather(1, keep[:, :, None].expand(-1, -1, width))
                    bias = bias.gather(2, keep[:, None, :, None].expand(-1, heads, -1, bias.size(-1)))
                z = F.scaled_dot_product_attention(q, k, v, attn_mask=bias, dropout_p=0.0)
                x = x + attn.out_proj(z.transpose(1, 2).reshape(n, -1, width))
                x = x + layer.linear2(F.gelu(layer.linear1(layer.norm2(x))))
            h = model.norm(x)
            logits = model.logit(h[:, 1:]).squeeze(-1).masked_fill(action == -2, -1e9)
            value = model.value(h[:, 0])
            return logits.numpy(), value.numpy()


class GuardedCrossNet(FastCrossNet):
    """Keep the original inference path for root probabilities and tight rollout votes."""
    def forward(self, samples):
        if len(samples) == 1:
            return G.Net.forward(self, samples)
        logits, value = super().forward(samples)
        if logits.shape[1] > 1:
            top = np.partition(logits, -2, axis=1)[:, -2:]
            # Wider than the observed float32 discrepancy (3.1e-5 per logit).
            if np.any(top[:, 1] - top[:, 0] <= 0.001):
                return G.Net.forward(self, samples)
        return logits, value
