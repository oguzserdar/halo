"""Golden model: 4-bit up/down saturating counter with enable and synchronous reset."""

import random

NAME = "sat_counter4"
FAMILY = "counter"
KIND = "seq"
INPUTS = [("rst", 1), ("en", 1), ("up", 1)]
OUTPUTS = [("count", 4), ("at_max", 1), ("at_min", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(0x5A7C4)
    count = None
    cycles = []
    # Long up-runs and down-runs so both saturation edges are exercised, with resets sprinkled in.
    plan = [(1, 0, 0)] * 2
    for _ in range(12):
        plan += [(0, 1, 1)] * rng.randint(3, 20)
        plan += [(0, rng.randint(0, 1), rng.randint(0, 1)) for _ in range(rng.randint(2, 6))]
        plan += [(0, 1, 0)] * rng.randint(3, 20)
        if rng.random() < 0.3:
            plan.append((1, rng.randint(0, 1), rng.randint(0, 1)))
    plan = plan[:192]
    while len(plan) < 192:
        plan.append((0, 1, 1))
    for rst, en, up in plan:
        if rst:
            count = 0
        elif en:
            count = min(count + 1, 15) if up else max(count - 1, 0)
        cycles.append(({"rst": rst, "en": en, "up": up},
                       {"count": count, "at_max": int(count == 15), "at_min": int(count == 0)}))
    for b in range(16):
        yield cycles[b * 12:(b + 1) * 12]
