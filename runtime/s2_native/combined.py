"""Stage the tested FanBudget Pro CPU fast paths on the pinned S2 engine sources."""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Unexpected source near {old!r}")
    return text.replace(old, new)


def insert_before(source, marker, insertion):
    """Keep the engine's original __LINE__-based unsupported-operation codes."""
    assert source.count(marker) == 1
    offset = source.index(marker)
    logical_line = 1
    for line in source[:offset].splitlines():
        directive = re.match(r'^#line (\d+)\b', line)
        logical_line = int(directive[1]) if directive else logical_line + 1
    return source[:offset] + insertion + f'\n#line {logical_line}\n' + source[offset:]


def patch_zones(directory):
    def edit(name, old, new, count=1):
        path = directory / name
        path.write_text(replace(path.read_text(), old, new, count))

    base = 'core_base.h'
    # move_zone_scan uses the original Core's four trailing padding bytes.
    edit(base, 'int32_t predict;', 'int32_t predict; uint32_t move_zone_scan; uint64_t move_zone_members[3];')
    path = directory / base
    path.write_text(insert_before(path.read_text(), 'GK_FN int zpop(Core',
                                  (HERE / 'zone_events.h').read_text()))
    edit(base, 'c->g.zone_n[z]--;', 'c->g.zone_n[z]--; record_zone_exit(c, z, s);')
    edit(base, 'c->g.zone[z][c->g.zone_n[z]++] = (int16_t)s;',
            'c->g.zone[z][c->g.zone_n[z]++] = (int16_t)s; record_zone_entry(c, z, s);')
    edit(base, 'c->g.zone_n[z]++;', 'c->g.zone_n[z]++; record_zone_entry(c, z, s);')

    hand_clear = 'c->g.zone_n[Z_HAND] = 0;'
    grave_clear = 'c->g.zone_n[Z_GRAVE] = 0;'
    edit('core_deck.h', grave_clear, 'clear_observed_pile(c, Z_GRAVE);', 2)
    for name in ('core_session.h', 'core_deck.h', 'core_synchro_base.h'):
        edit(name, hand_clear, 'clear_observed_pile(c, Z_HAND);')
    edit('core_synchro_base.h', 'c->g.zone[Z_HAND][hi] = (int16_t)top;',
            'record_zone_exit(c, Z_HAND, c->g.zone[Z_HAND][hi]); c->g.zone[Z_HAND][hi] = (int16_t)top; record_zone_entry(c, Z_HAND, top);')

    session = 'core_session.h'
    edit(session, 'memcpy(&c->g, g, sizeof(GkmsState));',
            'memcpy(&c->g, g, sizeof(GkmsState)); import_observed_piles(c);')
    signature = 'GK_OUTLINE uint64_t zone_mask(const Core *c, int k) {'
    edit(session, signature, signature + ' if (!(c->move_zone_scan & (1u << k))) return c->move_zone_members[k];')
    path = directory / session
    # Each zone reads live membership after all preceding trigger callbacks. A
    # listener always uses the stock snapshot of entrants taken before dispatch.
    path.write_text(insert_before(path.read_text(), '    // HIF-101: no trigger listens for this move',
                                  '''    if (!(c->move_zone_scan & (1u << k))) {
        const uint64_t entered = c->move_zone_members[k] & ~before;
        if (!entered) return;
        if (!c->phase_candidates[29 + k] && !(entered & (entered - 1))) {
            refresh_card(c, __builtin_ctzll(entered));
            return;
        }
    }'''))
    # Preserve the original Core stride in the checkpoint byte budget, then double the pool.
    edit('core_search.h', 'sizeof(Core) * 16', '__builtin_offsetof(Core, move_zone_members) * 32', 2)
    edit('core_search.h', 'CHECKPOINTS = 128', 'CHECKPOINTS = 256')


def patch_arena(src: Path):
    search = src / "core_search.h"
    contents = search.read_text()
    signature = "GK_FN void policy_search_native(Search *s)"
    instrumentation = "static inline void arena_count(int) {}\n"
    contents = replace(contents, signature, instrumentation + (HERE / "scratch_buffers.h").read_text() +
                       "\nGK_FN void policy_search_native(Search *s, ScratchBuffers &buffers)")
    contents = replace(contents, "static_cast<PrefixNode*>(malloc(sizeof(PrefixNode) * (s->P->transitions + S_MAXPATH + 1)))",
                       "buffers.get_prefix(s->P->transitions + S_MAXPATH + 1)")
    contents = replace(contents, "static_cast<CheckpointPool*>(malloc(sizeof(CheckpointPool)))", "buffers.get_pool()")
    contents = replace(contents, "    free(s->prefixes); free(s->snapshots);\n", "")
    search.write_text(contents)

    api = src / "api.cpp"
    contents = replace(api.read_text(), "    Search *s = (Search *)malloc(sizeof(Search));",
                       "    ScratchLease lease(P->transitions);\n    Search *s = lease.buffers.get_search();", 2)
    contents = replace(contents, "    policy_search_native(s);", "    policy_search_native(s, lease.buffers);", 2)
    contents = replace(contents, "    free(s);\n    return out->status;", "    return out->status;", 2)
    api.write_text(contents)


def pinned_block(source, start):
    index = source.index(start)
    return source[index:source.index("\n}", index) + 2]


def patch_effects(src: Path):
    session = src / "core_session.h"
    source = session.read_text()
    exam = (src / "core_exam.h").read_text()

    # Pull the exact handlers out of the pinned rules. Keep the same growth adjustment,
    # nested effect depth, tracing and public status callbacks for each effect.
    score_case = source.split("    case 1: {\n", 1)[1].split("\n    }\n    case 23:", 1)[0]
    buff_case = exam.split("case 10: {                                                // exam.py _apply_effect_body LESSON_BUFF\n", 1)[1].split("\n    }\n    case 5:", 1)[0]
    assert "add_parameter(c, calc, permil)" in score_case and "return S->lesson_buff" in buff_case
    typed = """
GK_FN void fx_score(Core *c, const Eff *e, int64_t permil) {
    int64_t value = E_v1(e);
SCORE_CASE
}
GK_FN int64_t fx_buff(Core *c, const Eff *e) {
    ExamStateP *S = ST(c);
BUFF_CASE
}
template<int Kind>
GK_FN void apply_fx_known(Core *c, const Eff *e, int64_t permil) {
    GK_TRACE_HOOK(c, e)
    if (effect_push(c, permil)) {
        if constexpr (Kind == 1) {
            fx_score(c, e, permil);
        } else {
            static_assert(Kind == 10);
            int64_t delta = fx_buff(c, e);
            if (delta > 0) raise_direct_status_change(c, 10, delta);
        }
        c->permil_depth--;
    }
}
""".replace("SCORE_CASE", score_case).replace("BUFF_CASE", buff_case)
    growth = pinned_block(source, "GK_FN void apply_card_effect(Core")
    assert growth.count("apply_effect(c, ") == 2
    growth = growth.replace("GK_FN void apply_card_effect(", "template<int Kind>\nGK_FN void fx_apply_card(")
    growth = growth.replace("int t = src->type;", "constexpr int t = Kind;")
    growth = growth.replace("apply_effect(c, ", "apply_fx_known<Kind>(c, ")
    preamble = typed + growth + """
GK_FN bool fx_unconditional(const MasterDesc *m, const Link &link) {
    const int trigger = link.trigger;
    return !link.once && (trigger < 0 || trigger == m->sid_empty)
        && trigger != m->sid_trg_lb6 && trigger != m->sid_trg_trouble2 && trigger != m->sid_trg_pb4;
}
"""
    source = insert_before(source, "GK_FN void run_card_effects(", preamble)
    fast = """
    {blank}
    if (pc->r.n_play == 2 && reps > 0 && !c->unsup) {
        const Link *link = pc->r.play;
        if (fx_unconditional(c->M, link[0]) && fx_unconditional(c->M, link[1])
            && (unsigned)link[0].effect < (unsigned)c->M->n_strings
            && (unsigned)link[1].effect < (unsigned)c->M->n_strings) {
            const Eff *a = eff_ptr(c, link[0].effect);
            if (a && a->type == 1) {
                const Eff *b = eff_ptr(c, link[1].effect);
                if (b && b->type == 10) {
                    {blank}
                    for (int64_t rep = 0; rep < reps; rep++) {
                        fx_apply_card<1>(c, &pc->r, a, permil);
                        if (c->unsup) return;
                        fx_apply_card<10>(c, &pc->r, b, permil);
                        if (c->unsup) return;
                    }
                    c->playing_resolved = outer;
                    view->lesson_add = lesson_add0;
                    return;
                }
            }
        }
    }""".replace("{blank}", "")
    source = insert_before(source, "    for (int64_t rep = 0; rep < reps; rep++) {", fast)
    session.write_text(source)


DRAIN_DRAW_PREFIX = """static inline void erase_drawn_prefix(int16_t *deck, int length, int take) {
    if (take <= 0) return;
    const int16_t last = deck[length - 1];
    const int remaining = length - take;
    memmove(deck, deck + take, sizeof(*deck) * remaining);
    // Repeated front removal leaves the old final element in every vacated slot.
    for (int i = remaining; i < length - 1; ++i) deck[i] = last;
}
"""


def patch_deck(source):
    assert source.count('GK_FN int deck_draw(') == 1
    old = '        for (int i = 0; i < take; i++) out[nd++] = (int16_t)zpop(c, Z_DECK, 0);'
    assert source.count(old) == 1
    source = source.replace('GK_FN int deck_draw(', DRAIN_DRAW_PREFIX+'\n#line 89\nGK_FN int deck_draw(')
    return source.replace(old, """        const int length = zlen(c, Z_DECK);
        for (int i = 0; i < take; i++) out[nd++] = c->g.zone[Z_DECK][i];
        erase_drawn_prefix(c->g.zone[Z_DECK], length, take);
        c->g.zone_n[Z_DECK] -= take;
#line 95""")


OLD_SAMPLE = """            double probs[S_MAXA];
            probabilities(&features, policy, probs);
            double draw = mt_random(&s->rng), total = 0;
            for (int i = 0; i < features.n; i++) {
                total += probs[i];
                if (draw < total) { chosen = i; break; }
            }"""


def patch_search_and_deck(src: Path):
    path = src / "core_search.h"
    text = path.read_text()
    text = replace(text, "0x9E3779B97F4A7C15ull) >> 40", "0x9E3779B97F4A7C15ull) >> 52")
    anchor = "static inline int prepare_physical("
    text = replace(text, anchor, (HERE / "replay_legal.h").read_text() + "\n" + anchor)
    text = replace(text, "legal_actions(&s->node, legal);", "replay_legal(&s->node, legal);", 2)
    anchor = "static inline int prefix_playout("
    text = replace(text, anchor, (HERE / "guarded_sample.h").read_text() + "\n" + anchor)
    # Exactly one draw per visit. The adaptation path still computes full probabilities.
    text = replace(text, OLD_SAMPLE, "            chosen = guarded_sample(features, policy, mt_random(&s->rng));")
    path.write_text(replace(text, "prefix_playout(", "prefix_mul_playout(", 2))

    # Batch removal only touches Z_DECK. It is not one of the three piles in the
    # zone-delta index. The archived code also reproduces the unused slot bytes.
    zone_index = (src / "core_base.h").read_text()
    assert "return z == Z_HAND ? 0 : z == Z_GRAVE ? 1 : z == Z_LOST ? 2 : -1;" in zone_index
    deck = src / "core_deck.h"
    deck.write_text(patch_deck(deck.read_text()))


def apply(directory):
    patch_zones(directory)
    patch_arena(directory)
    patch_effects(directory)
    patch_search_and_deck(directory)
