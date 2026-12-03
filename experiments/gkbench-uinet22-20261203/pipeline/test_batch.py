"""Batched against single inference on screens from rollouts of several questions; and the speed of each."""
import random, sys, time
import common as C, batchnet as B
C.setup_engine()
net = C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1)
obs = []
for qid in ["AS-HSAEP7SF"] + [u for u in sys.argv[1:]]:
    ref = C.referee(qid, 777)
    for k in range(3):
        r = C.world(ref, f"tb:{qid}:{k}")
        rng = random.Random(k)
        while not r.finished:
            o = r.obs()
            if len(o["legal"]) > 1:
                obs.append(o)
            r.step(tuple(rng.choice(o["legal"])))
print("screens", len(obs))
print("worst |logit diff|, argmax agree, n:", B.check_batch(net, obs))
for bs in (1, 16, 64, 128):
    chunk = obs[:bs] if bs <= len(obs) else (obs * (bs // len(obs) + 1))[:bs]
    t = time.process_time(); reps = max(1, 256 // bs)
    for _ in range(reps):
        B.logits(net, chunk)
    dt = (time.process_time() - t) / (reps * bs)
    print(f"batch {bs}: {1000 * dt:.2f} ms a screen")
