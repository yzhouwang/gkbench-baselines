// Bound the exact search to very small trees. A completed proof can stop this
// GNRPA only after it actually discovers the lexicographically best optimal path.
// Merely solving the perfect-information position never upgrades a P3 estimate.
struct SmallProof {
    Search *features;
    Core *stack[18];
    uint16_t path[18], best_path[18];
    int best_length, edges;
    int64_t best_score;
    bool have_best;
};

static inline bool enumerate_tree(SmallProof &proof, Core *c, int depth) {
    if (c->g.s_finished) {
        bool wins = !proof.have_best || c->g.st.score > proof.best_score;
        if (wins) { // actions descend in lexicographic order, so the first tie wins
            proof.best_score = c->g.st.score;
            proof.best_length = depth;
            memcpy(proof.best_path, proof.path, depth * sizeof(uint16_t));
            proof.have_best = true;
        }
        return true;
    }
    if (depth >= 17) return false;
    uint16_t acts[S_MAXA];
    TraceStep features;
    int n = choices(proof.features, c, true, acts, &features);
    if (n <= 0 || proof.features->failed || proof.edges + n > 64) return false;
    if (!proof.stack[depth+1])
        proof.stack[depth+1] = static_cast<Core*>(malloc(sizeof(Core)));
    Core *child = proof.stack[depth+1];
    if (!child) return false;
    for (int i = 0; i < n; i++) {
        if (++proof.edges > 64) return false;
        core_copy(child,c);
        uint16_t act = acts[i];
        if (step_code(child,act) != 0) return false; // no proof if any native failure is possible
        proof.path[depth] = act;
        if (!enumerate_tree(proof,child,depth+1)) return false;
    }
    return true;
}

static inline void try_certificate(Search *s) {
    if (!s->prefixes || s->P->lesson_stamina || s->P->variant != 2 ||
        s->root->R->limit_turn + s->root->g.st.extra_turns - s->root->g.s_turn > 1)
        return;
    SmallProof proof{};
    proof.features = static_cast<Search*>(malloc(sizeof(Search)));
    proof.stack[0] = static_cast<Core*>(malloc(sizeof(Core)));
    if (proof.features && proof.stack[0]) {
        Search *f = proof.features;
        f->rules = nullptr; f->P = s->P; f->root = s->root; f->prior = s->prior;
        f->failed = 0; f->n_keys = 0;
        memset(f->kid, 0xff, sizeof(f->kid));
        core_copy(proof.stack[0],s->root);
        if (enumerate_tree(proof,proof.stack[0],0) && proof.have_best) {
            s->proof_length = proof.best_length;
            s->proof_score = proof.best_score;
            memcpy(s->proof_path, proof.best_path, proof.best_length * sizeof(uint16_t));
        }
    }
    free(proof.features);
    for (Core *row : proof.stack) free(row);
}
