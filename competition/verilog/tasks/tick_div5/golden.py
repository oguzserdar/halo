import random

from benchlib import seq_batches

NAME = "tick_div5"
FAMILY = "divider"
KIND = "seq"
INPUTS = [("rst", 1), ("en", 1)]
OUTPUTS = [("phase", 3), ("tick", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(5005)
    phase = tick = 0
    cycles = []
    for i in range(192):
        rst = int(i < 2 or rng.random() < 0.02)
        en = int(rng.random() < 0.8)
        if rst:
            phase = tick = 0
        elif en:
            tick = int(phase == 4)
            phase = 0 if phase == 4 else phase + 1
        else:
            tick = 0
        cycles.append(({"rst": rst, "en": en}, {"phase": phase, "tick": tick}))
    return seq_batches(cycles)
