from benchlib import comb_batches, exhaustive

NAME = "gray_encode6"
FAMILY = "gray"
KIND = "comb"
INPUTS = [("bin", 6)]
OUTPUTS = [("gray", 6)]


def model(bin):
    return {"gray": bin ^ (bin >> 1)}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=4)
