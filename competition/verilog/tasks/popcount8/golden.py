from benchlib import comb_batches, exhaustive

NAME = "popcount8"
FAMILY = "popcount"
KIND = "comb"
INPUTS = [("x", 8)]
OUTPUTS = [("n", 4)]


def model(x):
    return {"n": bin(x).count("1")}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=16)
