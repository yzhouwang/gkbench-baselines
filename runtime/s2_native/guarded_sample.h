// Maximum arity is 16 in rules 67. For a menu with all logits finite,
// exp(max-max)=1 and all other weights are in [0,1]. The denominator T is
// the same rounded sum as the reference. The guard 128*DBL_EPSILON*T covers
// the prefix sum and scaled-draw rounding, and T times the errors in the
// reference divisions and ordered sum. Fall back anywhere the comparisons
// could disagree, including NaN/Inf inputs and a zero-weight boundary.
static inline int divide_reference(const double *w, int n, double T, double draw) {
    double p=0.0;
    for(int i=0;i<n-1;i++) {
        p += w[i]/T;
        if(draw<p) return i;
    }
    return n-1;
}
static inline int guarded_sample(const TraceStep &row, const double *policy, double draw
#ifdef GK_VERIFY_NEAR
    , bool *fallback = nullptr
#endif
) {
    const int n=row.n;
    const double eps=2.220446049250313080847263336181640625e-16;
    double w[S_MAXA], shift=0.0;
    bool all_finite=true;
    for(int i=0;i<n;i++) {
        double l=policy[row.key[i]]+row.bias[i];
        w[i]=l;
        all_finite &= __builtin_isfinite(l);
        if(i==0 || l>shift) shift=l;
    }
    double T=0.0;
    for(int i=0;i<n;i++) {
        w[i]=exp(w[i]-shift);
        T+=w[i];
    }
    if(all_finite && n<=16 && T>=1.0 && T<=16.0) {
        const double threshold=draw*T;
        const double margin=128.0*eps*T;
        const double low=threshold-margin, high=threshold+margin;
        double p=0.0;
        for(int i=0;i<n-1;i++) {
            p+=w[i];
            if(p<low) continue;
            if(p>high) return i;
#ifdef GK_VERIFY_NEAR
            if(fallback) *fallback=true;
#endif
            return divide_reference(w,n,T,draw);
        }
        return n-1;
    }
#ifdef GK_VERIFY_NEAR
    if(fallback) *fallback=true;
#endif
    return divide_reference(w,n,T,draw);
}
