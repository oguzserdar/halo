import random

from benchlib import seq_batches

NAME = "debounce4"
FAMILY = "debounce"
KIND = "seq"
INPUTS = [("rst", 1), ("noisy", 1)]
OUTPUTS = [("clean", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(4114)
    plan = [(1, 0), (1, 1)]
    level = 0
    while len(plan) < 192:
        level ^= 1
        plan += [(0, rng.randint(0, 1)) for _ in range(rng.randint(0, 3))]  # chatter
        plan += [(0, level)] * rng.randint(2, 9)  # a run that may or may not be long enough
        if rng.random() < 0.05:
            plan.append((1, rng.randint(0, 1)))
    plan = plan[:192]
    clean = cnt = 0
    cycles = []
    for rst, noisy in plan:
        if rst:
            clean = cnt = 0
        elif noisy == clean:
            cnt = 0
        elif cnt == 3:
            clean, cnt = noisy, 0
        else:
            cnt += 1
        cycles.append(({"rst": rst, "noisy": noisy}, {"clean": clean}))
    return seq_batches(cycles)
