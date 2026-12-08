import random

from benchlib import seq_batches

NAME = "edge_detector"
FAMILY = "edge"
KIND = "seq"
INPUTS = [("rst", 1), ("d", 1)]
OUTPUTS = [("rise", 1), ("fall", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(3131)
    plan = [(1, 0), (1, 1)]
    level = 0
    while len(plan) < 192:
        level ^= 1
        plan += [(0, level)] * rng.randint(1, 4)
        if rng.random() < 0.08:
            plan.append((1, rng.randint(0, 1)))
    plan = plan[:192]
    prev = rise = fall = 0
    cycles = []
    for rst, d in plan:
        if rst:
            prev = rise = fall = 0
        else:
            rise, fall, prev = int(d and not prev), int(prev and not d), d
        cycles.append(({"rst": rst, "d": d}, {"rise": rise, "fall": fall}))
    return seq_batches(cycles)
