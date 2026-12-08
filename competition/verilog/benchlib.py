"""Helpers the task golden models share: stimulus generation and batching into checks.

Golden models group their vectors into buckets (by default keyed on the low 4 bits of the packed input bus) only to
fix a stable, well-mixed stimulus order. gen_bench.py turns every vector into its own check.
"""

import itertools
import random


def pack(ports, values):
    word = 0
    for name, width in ports:
        word = (word << width) | values[name]
    return word


def exhaustive(ports):
    names = [n for n, _ in ports]
    for combo in itertools.product(*[range(1 << w) for _, w in ports]):
        yield dict(zip(names, combo))


def random_values(ports, seed, n, special=()):
    rng = random.Random(seed)
    yield from special
    for _ in range(n):
        yield {name: rng.getrandbits(w) for name, w in ports}


def comb_batches(ports, model, values, nb=16, bs=16, key=None):
    key = key or (lambda ins: pack(ports, ins) % nb)
    buckets = [[] for _ in range(nb)]
    for ins in values:
        k = key(ins)
        if len(buckets[k]) < bs:
            buckets[k].append((ins, model(**ins)))
            if all(len(b) == bs for b in buckets):
                break
    if not all(len(b) == bs for b in buckets):
        raise ValueError(f"stimulus filled only {[len(b) for b in buckets]} of {bs} per check")
    return buckets




def seq_batches(cycles, nb=16):
    bs = len(cycles) // nb
    if bs * nb != len(cycles):
        raise ValueError(f"{len(cycles)} cycles do not split into {nb} checks")
    return [cycles[i * bs:(i + 1) * bs] for i in range(nb)]
