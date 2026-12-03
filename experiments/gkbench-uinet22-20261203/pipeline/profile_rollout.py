"""Where a rollout's time goes: screen, encoding, network, engine step (one game's start, a few worlds)."""
import time, cProfile, pstats, io
import common as C
C.setup_engine()
net = C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1)
ref = C.referee("AS-HSAEP7SF", 12345)
T = dict(obs=0.0, enc=0.0, run=0.0, step=0.0, n=0)
import numpy as np
def timed_play(r):
    while not r.finished:
        t = time.process_time(); obs = r.obs(); T["obs"] += time.process_time() - t
        legal = [tuple(a) for a in obs["legal"]]
        if len(legal) > 1:
            t = time.process_time(); x = net.policy.encode(obs, net.policy.f); T["enc"] += time.process_time() - t
            t = time.process_time(); lg, = net.policy.sess.run(["logit"], {k: x[k] for k in net.policy.inputs}, net.run_options); T["run"] += time.process_time() - t
            a = legal[int(np.argmax(lg[0, :len(legal)]))]; T["n"] += 1
        else:
            a = legal[0]
        t = time.process_time(); r.step(a); T["step"] += time.process_time() - t
for k in range(4):
    timed_play(C.world(ref, f"prof:{k}"))
t = time.process_time(); w = C.world(ref, "prof:x"); print("world sample", round(time.process_time() - t, 4))
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in T.items()}, "per net decision ms", {k: round(1000 * T[k] / T["n"], 2) for k in ("obs", "enc", "run", "step")})
