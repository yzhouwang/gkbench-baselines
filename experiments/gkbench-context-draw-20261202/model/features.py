"""Shared public state features for fitting and deployment."""
import math

STATUS = (
    ("lesson_buff", 12.), ("parameter_buff", 8.), ("parameter_buff_multiple", 2.),
    ("review", 15.), ("aggressive", 12.), ("enthusiastic", 10.),
    ("full_power_point", 6.), ("extra_turn", 1.), ("stamina_consumption_down", 2.),
)
STANCES = ("Concentration", "Preservation", "FullPower")
ROLES = ("act", "men", "ido")
NAMES = ("turns_left", "last_two_turns", "stamina_fraction", "available_plays",
         "hand_size", "hand_playable", "grave_size", *("hand_" + r for r in ROLES),
         *(str(s) for s, _ in STATUS), *("stance_" + s for s in STANCES))


def public_features(obs):
    """Use the pre-action public screen. Counts and fractions are bounded."""
    exam, num, hand = obs["exam"], obs["num"], obs["hand"]
    remaining = max(0, exam["limit"] - exam["turn"])
    size = len(hand)
    roles = [c["id"].split("-") for c in hand]
    active = {}
    for key, amount, _ in obs.get("status", ()):
        active[key] = active.get(key, 0) + amount
    values = [
        min(1., remaining / max(1, exam["limit"])),
        float(remaining < 2),
        min(1., max(0., num["stamina"] / max(1., num["max_stamina"]))),
        min(3., num["playable"]) / 3,
        min(8, size) / 8,
        sum(bool(c.get("p")) for c in hand) / max(1, size),
        min(16, len(obs.get("grave", ()))) / 16,
    ]
    values.extend(sum(len(parts) > 2 and parts[2] == r for parts in roles) / max(1, size) for r in ROLES)
    values.extend(max(-2., min(2., math.asinh(active.get(s, 0.) / scale))) for s, scale in STATUS)
    stance = (obs.get("stance") or [None])[0]
    values.extend(float(stance == s) for s in STANCES)
    return values


def hand_ids(obs):
    return frozenset(c["id"] for c in obs["hand"])
