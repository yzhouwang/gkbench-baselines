// Replaying a known world/action prefix needs the entry refresh but not the menu.
// Under synchro or effect-113 limits preserve the full legality pass.
// For ordinary cards with a trigger preserve the order of potentially effectful checks.
// Plain cost checks touch output locals only. Keep the published rules-67 refresh sequence.
static inline void replay_legal(Core *c, int32_t *legal) {
    if (c->g.s_finished) return;
    if (c->R->synchro || ST(c)->play_card_limits.n) {
        legal_actions(c, legal);
        return;
    }
    int32_t prev_unsup = c->unsup, prev_info = c->unsup_info;
    for (int i = 0; i < zlen(c, Z_HAND); i++) refresh_card(c, zget(c, Z_HAND, i));
    c->unsup = prev_unsup; c->unsup_info = prev_info;
    for (int i = 0; i < zlen(c, Z_HAND); i++) {
        const int slot = zget(c, Z_HAND, i);
        if (c->res[slot].play_trigger >= 0) (void)can_play(c, slot);
    }
}
