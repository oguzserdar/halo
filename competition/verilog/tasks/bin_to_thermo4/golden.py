from benchlib import comb_batches, exhaustive

NAME = "bin_to_thermo4"
FAMILY = "thermometer"
KIND = "comb"
INPUTS = [("b", 4)]
OUTPUTS = [("t", 15)]


def model(b):
    return {"t": (1 << b) - 1}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=1)
