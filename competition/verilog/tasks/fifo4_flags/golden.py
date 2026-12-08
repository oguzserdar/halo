import random

from benchlib import seq_batches

NAME = "fifo4_flags"
FAMILY = "fifo"
KIND = "seq"
INPUTS = [("rst", 1), ("push", 1), ("pop", 1)]
OUTPUTS = [("count", 3), ("full", 1), ("empty", 1)]
RESET = ("rst", 1, "sync")  # the spec states a synchronous, active-high reset


def batches():
    rng = random.Random(4404)
    plan = [(1, 0, 0), (1, 1, 1)]
    while len(plan) < 192:
        mode = rng.choice(["fill", "drain", "mix", "both"])
        n = rng.randint(4, 12)
        for _ in range(n):
            if mode == "fill":
                plan.append((0, 1, int(rng.random() < 0.2)))
            elif mode == "drain":
                plan.append((0, int(rng.random() < 0.2), 1))
            elif mode == "both":
                plan.append((0, 1, 1))
            else:
                plan.append((0, rng.randint(0, 1), rng.randint(0, 1)))
        if rng.random() < 0.15:
            plan.append((1, rng.randint(0, 1), rng.randint(0, 1)))
    plan = plan[:192]
    count, cycles = 0, []
    for rst, push, pop in plan:
        if rst:
            count = 0
        else:
            do_push = push and count < 4
            do_pop = pop and count > 0
            count += int(do_push) - int(do_pop)
        cycles.append(({"rst": rst, "push": push, "pop": pop},
                       {"count": count, "full": int(count == 4), "empty": int(count == 0)}))
    return seq_batches(cycles)
