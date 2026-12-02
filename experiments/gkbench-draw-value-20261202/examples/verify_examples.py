"""Reproduce both card orders by the pre-shuffle inverse, and replay the public moves."""
import ctypes as C
from collections import Counter
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
libfile = HERE.parent / "labels/libgkmscore-inverse.dylib"
os.environ["GKMSCLIGPU_LIB"] = os.environ["UINET_NATIVE_LIB"] = str(libfile)
from repeated_draws import Referee, set_rng, source


def main():
    source.init()
    total, turns = 0, 0
    next_actions = {}
    for result in source.read(HERE / "paired.json"):
        case = result["case"]
        outcomes = {side: Counter() for side in ("a", "b")}
        next_actions[case["id"]] = outcomes
        b = Referee(source.config(case["id"]), case["seed"]).battle
        record = source.read(HERE.parent / "labels/games" / case["family"] / "0.json")
        for m in record["moves_a"][:case["decision"]]:
            b.step(tuple(m))
        obs, action = source.policy(b)
        assert source.digest(source.enc(obs)) == case["public_hash"]
        lib = b.session._lib
        assert Path(lib._name).resolve() == libfile.resolve()
        lib.pre_begin.argtypes = [C.c_void_p, C.c_int, C.c_int]
        lib.pre_begin.restype = None
        lib.pre_done.argtypes = []
        lib.pre_done.restype = C.c_int
        for r in result["rows"]:
            for side in ("a", "b"):
                child = b.clone()
                set_rng(child, r["rng"])
                natural = r["a_natural"] == (side == "a")
                if not natural:
                    lib.pre_begin(child.session._core, r["inside"], r["outside"])
                child.step(action)
                if not natural:
                    assert lib.pre_done() == 1
                assert hashlib.sha256(bytes(child.session._export())).hexdigest() == r["post_" + side]
                for i, move in enumerate(r["moves_" + side]):
                    visible, public_action = source.policy(child)
                    assert tuple(move) == public_action
                    if i == 0:
                        if move[0] == "play":
                            card = visible["hand"][move[1]]
                            description = f"play {card['id']} +{card['u']}"
                        else:
                            description = str(tuple(move))
                        outcomes[side][description] += 1
                    child.step(tuple(move))
                    turns += 1
                assert child.finished and child.score == r[side]
                total += 1
    (HERE / "verification.json").write_text(json.dumps(
        {"terminal_trajectories": total, "public_continuation_moves": turns,
         "inverse_library_sha": hashlib.sha256(libfile.read_bytes()).hexdigest()}, indent=2) + "\n")
    (HERE / "first-public-actions.json").write_text(json.dumps(next_actions, indent=2) + "\n")


if __name__ == "__main__":
    main()
