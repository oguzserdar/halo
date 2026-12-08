import random

from benchlib import comb_batches

NAME = "onehot_mux4x8"
FAMILY = "mux"
KIND = "comb"
INPUTS = [("sel", 4), ("d0", 8), ("d1", 8), ("d2", 8), ("d3", 8)]
OUTPUTS = [("y", 8)]


def model(sel, d0, d1, d2, d3):
    table = {1: d0, 2: d1, 4: d2, 8: d3}
    return {"y": table.get(sel, 0)}


def values():
    rng = random.Random(4848)
    while True:
        sel = rng.choice([1, 2, 4, 8]) if rng.random() < 0.7 else rng.getrandbits(4)
        yield {"sel": sel, "d0": rng.getrandbits(8), "d1": rng.getrandbits(8),
               "d2": rng.getrandbits(8), "d3": rng.getrandbits(8)}


def batches():
    return comb_batches(INPUTS, model, values(), bs=16)
