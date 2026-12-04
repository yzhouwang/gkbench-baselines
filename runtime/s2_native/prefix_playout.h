// The world and native draw stream are fixed for a single P3 continuation.
// A prefix of concrete actions thus identifies its full state, including chance.
// Previously visited prefixes store the action features, successor IDs and score.
// Replay a prefix in the game engine only when entering an unexplored edge.
struct PrefixNode {
    TraceStep features;
    uint16_t actions[S_MAXA], children[S_MAXA];
    int64_t score, stamina;
    bool finished;
    uint16_t closed_edges;
    uint16_t visits;
    int16_t snapshot;
};

static inline void prefix_init(PrefixNode &node, const Core *c) {
    node.closed_edges = 0;
    node.finished = c->g.s_finished;
    node.score = c->g.st.score;
    node.stamina = c->g.st.stamina;
    node.features.n = -1;
    node.visits = 0;
    node.snapshot = -1;
    memset(node.children, 0, sizeof(node.children));
}

static inline int step_code(Core *c, uint16_t action) {
    const int kind = action >> 8;
    return session_step(c, kind == 0 ? 1 : kind == 1 ? 2 : 0, action & 255);
}

static inline int prepare_physical(Search *s, const Completion *path, PrefixNode **route, int &depth, int expected) {
    // Resume at the deepest previously saved state on exactly this prefix.
    for (int d = expected; d > depth && d > 0; --d) {
        const int index = route[d]->snapshot;
        if (index >= 0) {
            restore_checkpoint(&s->node, s->snapshots, index);
            depth = d;
            break;
        }
    }
    if (depth < 0) {
        core_copy(&s->node, s->root);
        depth = 0;
    }
    while (depth < expected) {
        // legal_actions performs the same on-entry hand refresh as choices.
        int32_t legal[64];
        legal_actions(&s->node, legal);
        if (step_code(&s->node, path->path[depth]) != 0) {
            s->failed = 2;
            return 0;
        }
        depth++;
    }
    if (expected > 0 && expected % 3 == 1 && route[expected]->visits >= 2 &&
        route[expected]->snapshot < 0 && s->snapshots && s->snapshot_count < CHECKPOINTS) {
        const int index = s->snapshot_count;
        if (save_checkpoint(s->snapshots, index, &s->node)) {
            route[expected]->snapshot = index;
            ++s->snapshot_count;
        }
    }
    return 1;
}

static inline int prefix_playout(Search *s, const double *policy, int greedy) {
    PrefixNode *node = s->prefixes;
    Completion *line = &s->scratch;
    line->n = 0;
    line->has_trace = 2;
    int physical_depth = -1;
    PrefixNode *route[S_MAXPATH + 1];
    while (!node->finished) {
        if (!greedy && stopped(s)) { s->res->incomplete_rollouts++; return 0; }
        if (line->n >= S_MAXPATH) { s->failed = 2; return 0; }
        route[line->n] = node;
        node->visits++;
        const bool new_features = node->features.n < 0;
        if (new_features) {
            if (!prepare_physical(s, line, route, physical_depth, line->n)) return 0;
            const int m = choices(s, &s->node, s->P->variant == 2, node->actions, &node->features);
            if (s->failed) return 0;
            if (m <= 0) { s->failed = 2; return 0; }
        }
        const TraceStep &features = node->features;
        int chosen = features.n - 1;
        if (greedy) {
            if (!prepare_physical(s, line, route, physical_depth, line->n)) return 0;
            const int idx = greedy_policy(&s->node);
            const int wanted = idx < 0 ? acode(1,0) : acode(2,idx);
            chosen = 0;
            while (chosen < features.n && node->actions[chosen] != wanted) chosen++;
            if (chosen == features.n) { s->failed = 2; return 0; }
        } else {
            double probs[S_MAXA];
            probabilities(&features, policy, probs);
            double draw = mt_random(&s->rng), total = 0;
            for (int i = 0; i < features.n; i++) {
                total += probs[i];
                if (draw < total) { chosen = i; break; }
            }
        }
        line->refs[line->n] = TraceRef{&features, chosen};
        uint16_t code = node->actions[chosen];
        uint16_t child = node->children[chosen];
        if (!child) {
            if (!prepare_physical(s, line, route, physical_depth, line->n)) return 0;
            // Features can be cached even when the scratch game state just had
            // to be replayed; replay lands immediately before the hand refresh.
            if (!new_features) {
                int32_t legal[64];
                legal_actions(&s->node, legal);
            }
            const int status = step_code(&s->node, code);
            if (status) {
                s->failed = status == 1 ? 1 : 2;
                s->res->unsup_line = s->node.unsup;
                s->res->unsup_info = s->node.unsup_info;
                return 0;
            }
            physical_depth++;
            child = ++s->prefix_count;
            prefix_init(s->prefixes[child], &s->node);
            node->children[chosen] = child;
        }
        node = &s->prefixes[child];
        line->path[line->n++] = code;
        s->res->expansions++; // Keep the logical transition budget on cache hits.
    }
    line->score = node->score;
    line->major = 0;
    line->minor = s->P->lesson_stamina ? node->stamina : 0;
    s->res->rollouts++;
    commit(s, line);
    // A fixed world has deterministic transitions. Starting with the terminal
    // leaf, close a parent iff every legal edge leads to an already closed child.
    // All legal routes and possible failures have then been seen. Later GNRPA
    // trajectories cannot improve even the score/path tie breakers.
    bool closed = true;
    for (int d = line->n - 1; closed && d >= 0; --d) {
        PrefixNode *parent = route[d];
        parent->closed_edges |= 1u << line->refs[d].chosen;
        closed = parent->closed_edges == (1u << parent->features.n) - 1;
    }
    const bool proved = line->n == s->proof_length && line->score == s->proof_score &&
        memcmp(line->path, s->proof_path, line->n * sizeof(uint16_t)) == 0;
    if (closed || proved) s->prefix_complete = 1;
    return 1;
}
