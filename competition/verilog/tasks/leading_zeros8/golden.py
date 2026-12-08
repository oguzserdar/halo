from benchlib import comb_batches, exhaustive

NAME = "leading_zeros8"
FAMILY = "leading_zeros"
KIND = "comb"
INPUTS = [("x", 8)]
OUTPUTS = [("lz", 4)]


def model(x):
    return {"lz": 8 - x.bit_length()}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=16)
