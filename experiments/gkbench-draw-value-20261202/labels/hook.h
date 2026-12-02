// Capture only the first ordinary partial recycle for this real action.
struct DrawWitness {
    int n,k,inside,outside;
    int before[256],after[256],id[256],up[256];
    uint32_t rng_before,rng_after;
};
static thread_local Core *draw_target=nullptr;
static thread_local int draw_mode=0, draw_i=0,draw_j=0;
static thread_local DrawWitness draw_obs={};
static inline void dose_swap(Core *c,int k) {
    if (draw_target!=c || draw_obs.n || c->R->synchro) return;
    int n=zlen(c,Z_DECK);
    if (k<=0 || k>=n || n>256) return;
    auto &d=draw_obs; d.n=n; d.k=k; d.rng_before=c->g.rng;
    for(int p=0;p<n;p++) {
        int slot=zget(c,Z_DECK,p); d.before[p]=slot;
        auto &card=c->g.cards[slot];
        d.id[p]=card.produce_card_id;d.up[p]=card.current_upgrade_count;
    }
    if (draw_mode && draw_i>=0 && draw_i<k && draw_j>=k && draw_j<n) {
        auto &zone=c->g.zone[Z_DECK];
        auto temp=zone[draw_i]; zone[draw_i]=zone[draw_j];zone[draw_j]=temp;
    }
    for(int p=0;p<n;p++) d.after[p]=zget(c,Z_DECK,p);
    d.rng_after=c->g.rng;
}
