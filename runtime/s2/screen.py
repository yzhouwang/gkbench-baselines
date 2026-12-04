"""Render the full public UI projection without decoding unrelated simulator fields."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path


@lru_cache(maxsize=1)
def verified_layout():
    from GakumasCLI.native import layout, native_session
    from uinet import uiobs

    fingerprints = [
        (layout, '2fa735ce4b131bc2e4cbc7ba929fdc8bd1501919c52f4ace4aa71b5f3ace7dea'),
        (native_session, 'f6e7b7dddf8e9d3c51da7ad87d259383636af83307a9f8a183a800c8b622e2e8'),
        (uiobs, 'e85debba7aa89b4b4b66e6c0c5a75057e94479da5efe707910d27b6d29499aa0'),
    ]
    return all(sha256(Path(module.__file__).read_bytes()).hexdigest() == fingerprint
               for module, fingerprint in fingerprints)


@lru_cache(maxsize=1)
def _renderer():
    from GakumasCLI.native import layout, native_session
    from uinet import uiobs

    def original(session):
        screen = uiobs.from_session(session, {}, ())
        return json.dumps(screen, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

    if not verified_layout():
        return original

    layer_lists = set(layout.STATE_TUPLE_LISTS)

    class State:
        def __init__(self, session, packed):
            self.view = session.state
            self.st = packed.st
            self.ctx = session._round.ctx

        def __getattr__(self, name):
            st, ctx = self.st, self.ctx
            if name in layer_lists:
                layers = getattr(st, name)
                if not layers.n:
                    return ()
                return native_session._plain(layout._unpack_state_tuple_list(name, layers, ctx))
            if name == 'card_draw_down_for':
                # This method exists on the Python ExamState only. Native _StateView
                # consults the portable record and raises AttributeError on lookup.
                raise AttributeError(name)
            if name == '_timed_gain_layers':
                tg = st.timed_gain_layers
                return {
                    ctx.s(tg.name[i]): [
                        dict(expire=layout._unopt(tg.expire[i][j]),
                             value=layout._num_unpack(tg.value[i][j]), fresh=int(tg.fresh[i][j]))
                        for j in range(tg.nl[i])
                    ] for i in range(tg.n)
                }
            if name == 'trigger_effect_states':
                return [dict(enchant_id=ctx.s(t.enchant_id), spent_total=t.spent_total,
                             limit_count=t.limit_count, remaining_turns=layout._unopt(t.remaining_turns))
                        for t in st.tes[:st.n_tes]]
            if name in ('effect_timer_queue', 'end_turn_timer_queue'):
                timers = getattr(st, name)
                return {timers.turn[i]: [layout._timer_id(ctx, timers.ids[i][j])
                                         for j in range(timers.nids[i])] for i in range(timers.n)}
            if name == 'play_card_cost_changes':
                return [dict(search=ctx.s(c.search_id), value=c.value, remaining=c.remaining)
                        for c in st.play_card_cost_changes[:st.n_play_card_cost_changes]]
            if name == 'effect_play_count_buffs':
                return [dict(search_id=ctx.s(b.search_id), repeat_count=b.repeat_count,
                             remaining_uses=b.remaining_uses, until_turn=layout._unopt(b.until_turn))
                        for b in st.effect_play_count_buffs[:st.n_effect_play_count_buffs]]
            # The native scalar view already maps the packed scalar with all presence
            # flags, type conversions and string-enum translations.
            return getattr(self.view, name)

    class Deck:
        def __init__(self, packed, ctx):
            self.g, self.ctx = packed, ctx

        def __getattr__(self, name):
            zone = native_session.ZONE[name]
            g, lookup = self.g, self.ctx.s
            cards = []
            for slot in g.zone[zone][:g.zone_n[zone]]:
                c = g.cards[slot]
                card = dict(produce_card_id=lookup(c.produce_card_id), current_upgrade_count=c.current_upgrade_count)
                if c.has_customizes and c.n_customizes:
                    card['customizes'] = [dict(id=lookup(c.customize_id[i]), customize_count=c.customize_count[i])
                                          for i in range(c.n_customizes)]
                if c.has_grows and c.n_grows:
                    card['dynamic_grow_effect_ids'] = [lookup(k) for k in c.grows[:c.n_grows]]
                cards.append(card)
            return cards

    class View:
        def __init__(self, session):
            self.turn = session.turn
            # Same call and same side effect on cached costs as UIObs.from_session.
            # Capture all visible fields *after* that call has refreshed the hand.
            self.legal = session.legal_actions()
            packed = session._export()
            self.deck = Deck(packed, session._round.ctx)
            self.state = State(session, packed)
            self.config = session.config
            self.drinks = session.drinks

        def legal_actions(self):
            return self.legal

    def public_screen(session):
        if type(session) is not native_session.NativeExamSession:
            return original(session)
        screen = uiobs.from_session(View(session), {}, ())
        return json.dumps(screen, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

    return public_screen


def public_screen(session):
    return _renderer()(session)
