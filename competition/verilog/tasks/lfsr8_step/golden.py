import random

from benchlib import seq_batches

NAME = "lfsr8_step"
FAMILY = "lfsr"
KIND = "seq"
INPUTS = [("rst", 1), ("load", 1), ("en", 1), ("seed", 8)]
OUTPUTS = [("q", 8)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def step(q):
    fb = (q >> 7 ^ q >> 5 ^ q >> 4 ^ q >> 3) & 1
    return ((q << 1) & 0xFF) | fb


def batches():
    rng = random.Random(8118)
    q, cycles = None, []
    for i in range(192):
        rst = int(i < 2 or rng.random() < 0.02)
        load = int(rng.random() < 0.06)
        en = int(rng.random() < 0.85)
        seed = rng.getrandbits(8)
        if rst:
            q = 0x01
        elif load:
            q = seed
        elif en:
            q = step(q)
        cycles.append(({"rst": rst, "load": load, "en": en, "seed": seed}, {"q": q}))
    return seq_batches(cycles)
