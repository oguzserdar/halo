import random

from benchlib import comb_batches

NAME = "signed_cmp8"
FAMILY = "comparator"
KIND = "comb"
INPUTS = [("a", 8), ("b", 8)]
OUTPUTS = [("lt", 1), ("eq", 1), ("gt", 1)]


def s8(v):
    return v - 256 if v & 0x80 else v


def model(a, b):
    return {"lt": int(s8(a) < s8(b)), "eq": int(a == b), "gt": int(s8(a) > s8(b))}


def values():
    rng = random.Random(1288)
    while True:
        a = rng.getrandbits(8)
        b = a if rng.random() < 0.25 else rng.getrandbits(8)
        yield {"a": a, "b": b}


def batches():
    return comb_batches(INPUTS, model, values(), bs=16)
