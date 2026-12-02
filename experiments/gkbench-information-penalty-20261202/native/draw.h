// An immediately consumed batch after a full Fisher–Yates graveyard recycle.
// The number of cards is fixed before the shuffle. No support RNG or move
// trigger has run on any of these cards yet. A partial/ordered stock never
// enters this hook. Core::info_sum follows the trajectory through core_copy.
static thread_local const double *info_weights = nullptr;
static thread_local int info_weight_count = 0;
static thread_local double info_scale = 0.;
static thread_local double info_best_sum = 0.;
static thread_local int info_best_events = 0;

static inline void info_after_recycle(Core *c, int k) {
    const int n = zlen(c, Z_DECK);
    if (!info_weights || c->R->synchro || k <= 0 || k >= n) return;
    double drawn = 0., stock = 0.;
    for (int i = 0; i < n; ++i) {
        const Card &cd = c->g.cards[zget(c, Z_DECK, i)];
        const CardRow *r = card_row(c, cd.produce_card_id, cd.current_upgrade_count);
        if (!r) r = card_row(c, cd.produce_card_id, 0);
        const int index = r ? static_cast<int>(r - c->M->cards) : -1;
        const double mass = index >= 0 && index < info_weight_count ? info_weights[index] : 0.;
        stock += mass;
        if (i < k) drawn += mass;
    }
    c->info_sum += info_scale * (drawn - static_cast<double>(k) / n * stock);
    ++c->info_events;
}
