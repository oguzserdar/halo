import random

from benchlib import seq_batches

NAME = "seq_detect1011"
FAMILY = "sequence_detector"
KIND = "seq"
INPUTS = [("rst", 1), ("x", 1)]
OUTPUTS = [("hit", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(1011)
    plan = [(1, 0), (1, 1)]
    while len(plan) < 192:
        if rng.random() < 0.35:
            plan += [(0, b) for b in (1, 0, 1, 1)]
            if rng.random() < 0.5:
                plan += [(0, b) for b in (0, 1, 1)]  # overlapping second match: 1011011
        else:
            plan.append((0, rng.randint(0, 1)))
        if rng.random() < 0.03:
            plan.append((1, rng.randint(0, 1)))
    plan = plan[:192]
    h = hit = 0
    cycles = []
    for rst, x in plan:
        if rst:
            h = hit = 0
        else:
            hit = int(((h << 1) | x) & 0xF == 0b1011)
            h = ((h << 1) | x) & 0x7
        cycles.append(({"rst": rst, "x": x}, {"hit": hit}))
    return seq_batches(cycles)
