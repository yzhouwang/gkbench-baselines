"""The settings of the study (PLAN.md §3). A setting is a name, its knob group and the parameters it changes from
policy.DEFAULTS (the frozen FanBudget). Fixed before any tuning game; the factorial's cells are added in a later,
separately committed block (they are products of screened levels, so they need no new knob).
"""
from __future__ import annotations

from fbtune.policy import DEFAULTS, check_params

# name: (group, params)
SCREEN = {
    "control": ("control", {}),
    # low-entropy (screen) path
    "low-gate-1.5": ("low", dict(low_gate=1.5)),
    "low-gate-2.0": ("low", dict(low_gate=2.0)),
    "low-margin-0.01": ("low", dict(low_margin=0.01)),
    "low-margin-0.05": ("low", dict(low_margin=0.05)),
    "low-seq-z2": ("low", dict(low_rule="seq", seq_z=2.0, seq_min=4, seq_cap=16)),
    # rich (expanded) path
    "rich-gate-2.0": ("rich", dict(rich_gate=2.0)),
    "rich-16": ("rich", dict(rich_lo=16, rich_hi=16)),
    # ordinary worlds and the bank's income
    "ord-12": ("worlds", dict(ord_worlds=12)),
    "ord-20": ("worlds", dict(ord_worlds=20, income=40)),
    "ord-8": ("worlds", dict(ord_worlds=8, income=16, low_block=2, low_rest=4, rich_lo=12, rich_hi=16)),
    "ord-32": ("worlds", dict(ord_worlds=32, income=64, low_block=8, low_rest=16, rich_lo=48, rich_hi=64)),
    "income-40": ("worlds", dict(income=40)),
    # native search: transitions alone, and jointly with worlds at about equal CPU ("search" group)
    "trans-2500": ("search", dict(transitions=2_500)),
    "trans-5000": ("search", dict(transitions=5_000)),
    "trans-12000": ("search", dict(transitions=12_000)),
    "trans-20000": ("search", dict(transitions=20_000)),
    "trans-40000": ("search", dict(transitions=40_000)),
    "joint-x2": ("search", dict(transitions=5_000, ord_worlds=32, income=64, low_block=8, low_rest=16,
                                rich_lo=48, rich_hi=64)),
    "joint-half": ("search", dict(transitions=20_000, ord_worlds=8, income=16, low_block=2, low_rest=4,
                                  rich_lo=12, rich_hi=16)),
    # shared prefix and grouping of the sampled worlds
    "prefix-0": ("prefix", dict(prefix=0)),
    "prefix-2": ("prefix", dict(prefix=2)),
    "prefix-8": ("prefix", dict(prefix=8)),
    "group-4": ("prefix", dict(group=4)),
    # the native search's prior
    "prior-off": ("prior", dict(prior_scale=0.0)),
    "prior-0.5": ("prior", dict(prior_scale=0.5)),
    "prior-2": ("prior", dict(prior_scale=2.0)),
    # comparison of candidates
    "est-logpair": ("estimator", dict(estimator="logpair")),
}

FACTORIAL: dict = {}     # filled after the screen (PLAN.md §5), in its own commit, by compose()


class Invalid(ValueError):
    """A factorial cell that cannot be played as the union of its levels (PLAN.md amendment 1, review P0-2)."""


def compose(levels):
    """The parameters of a factorial cell: the union of its levels' changes from DEFAULTS.

    Rules (amendment 1): levels come from distinct groups; a parameter set by two levels must get the same value from
    both, else the cell is invalid (there is no precedence order, so no cell depends on the order of its levels); the
    union must pass policy.check_params (world counts multiples of the group size, the bank never negative, a
    sequential rule that can stop early). Returns (name, params); raises Invalid."""
    levels = sorted(levels)
    groups = [SCREEN[n][0] for n in levels]
    if "control" in groups or len(set(groups)) != len(groups):
        raise Invalid(f"levels must come from distinct non-control groups: {levels}")
    out: dict = {}
    for n in levels:
        for k, v in SCREEN[n][1].items():
            if k in out and out[k] != v:
                raise Invalid(f"{k} set to {out[k]} and {v}")
            out[k] = v
    try:
        check_params(out)
    except ValueError as e:
        raise Invalid(str(e)) from None
    return "+".join(levels), out


def all_settings():
    out = dict(SCREEN)
    out.update(FACTORIAL)
    for name, (_g, p) in out.items():
        check_params(p)
    return out


def known(name):
    """True if NAME is a screened setting, a registered cell, or a valid composition "a+b[+c]" of screened levels
    (amendment A15: a factorial cell is played by its composed name, so no registry commit is needed)."""
    try:
        changes(name)
        return True
    except (KeyError, Invalid):
        return False


def changes(name):
    """The parameters NAME changes from DEFAULTS. A name with "+" is composed by compose() (A2's rules); the name must
    be compose()'s canonical form (levels sorted), so one cell has one name. Raises KeyError or Invalid."""
    table = all_settings()
    if name in table:
        return dict(table[name][1])
    if "+" in name:
        canon, p = compose(name.split("+"))
        if canon != name:
            raise Invalid(f"{name}: the cell's name is {canon}")
        return p
    raise KeyError(name)


def params(name):
    return dict(DEFAULTS, **changes(name))
