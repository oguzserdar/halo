import random

from benchlib import comb_batches, exhaustive

NAME = "barrel_rotate8"
FAMILY = "shifter"
KIND = "comb"
INPUTS = [("data", 8), ("amt", 3), ("dir", 1)]
OUTPUTS = [("y", 8)]


def model(data, amt, dir):
    if dir == 0:
        y = ((data << amt) | (data >> (8 - amt))) & 0xFF
    else:
        y = ((data >> amt) | (data << (8 - amt))) & 0xFF
    return {"y": y}


def batches():
    values = list(exhaustive(INPUTS))
    random.Random(808).shuffle(values)
    return comb_batches(INPUTS, model, values, bs=16)
