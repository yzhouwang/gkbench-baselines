"""Check finite-PRNG departures from exchangeability without a rollout optimizer."""
import ctypes as C
import hashlib
import json
import math
from pathlib import Path
import random

HERE=Path(__file__).resolve().parent
KERNEL=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/native/build/libgkmscore.dylib')

def main():
    lib=C.CDLL(str(KERNEL))
    lib.gk_shuffle.argtypes=[C.POINTER(C.c_uint32),C.POINTER(C.c_int32),C.c_int]
    lib.gk_shuffle.restype=C.c_int
    model=json.loads((HERE.parent/'value/model.json').read_bytes())
    weights=[w for _,tiers in sorted(model['weights'].items()) for _,w in sorted(tiers.items(),key=lambda x:int(x[0])) if w!=0]
    rows=[]
    samples=65536
    for n,k in [(2,1),(3,1),(5,2),(8,3),(16,3),(32,3),(48,5)]:
        rng=random.Random(f"info-recycle-position-v1:{n}:{k}")
        phi=rng.sample(weights,n)
        stock=sum(phi)
        hits=[0]*n;avg=ss=0.
        initial=(C.c_int32*n)(*range(n))
        target=(C.c_int32*n)()
        for j in range(samples):
            C.memmove(target,initial,C.sizeof(target))
            seed=C.c_uint32(rng.randrange(1,2**32))
            assert lib.gk_shuffle(C.byref(seed),target,n)==0
            delta=-k*stock/n
            for i in range(k):
                pos=target[i];hits[pos]+=1;delta+=phi[pos]
            avg+=delta;ss+=delta**2
        avg/=samples
        var=(ss-samples*avg*avg)/(samples-1)
        rows.append(dict(n=n,k=k,replicates=samples,mean_price=avg,se=math.sqrt(var/samples),
                         mean_over_sd=avg/math.sqrt(var),
                         max_absolute_inclusion_probability_error=max(abs(v/samples-k/n) for v in hits),
                         expected_inclusions=k/n,inclusion_counts=hits))
    output=dict(kernel_sha=hashlib.sha256(KERNEL.read_bytes()).hexdigest(),conditional_on='independent uniform nonzero xorshift32 state at shuffle entry',rows=rows)
    (HERE/'shuffle-check.json').write_text(json.dumps(output,indent=2)+'\n')
    print([(r['n'],round(r['mean_over_sd'],4),round(r['max_absolute_inclusion_probability_error'],4)) for r in rows])
if __name__=='__main__':main()
