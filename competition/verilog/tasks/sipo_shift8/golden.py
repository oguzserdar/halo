import random

from benchlib import seq_batches

NAME = "sipo_shift8"
FAMILY = "shift_register"
KIND = "seq"
INPUTS = [("rst", 1), ("en", 1), ("din", 1)]
OUTPUTS = [("q", 8), ("valid", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(7788)
    q = cnt = valid = 0
    cycles = []
    for i in range(192):
        rst = int(i < 2 or rng.random() < 0.02)
        en = int(rng.random() < 0.8)
        din = rng.getrandbits(1)
        if rst:
            q = cnt = valid = 0
        elif en:
            q = ((q << 1) | din) & 0xFF
            valid = int(cnt == 7)
            cnt = (cnt + 1) % 8
        else:
            valid = 0
        cycles.append(({"rst": rst, "en": en, "din": din}, {"q": q, "valid": valid}))
    return seq_batches(cycles)
