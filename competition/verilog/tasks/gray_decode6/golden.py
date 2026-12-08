from benchlib import comb_batches, exhaustive

NAME = "gray_decode6"
FAMILY = "gray"
KIND = "comb"
INPUTS = [("gray", 6)]
OUTPUTS = [("bin", 6)]


def model(gray):
    b = 0
    for i in range(5, -1, -1):
        b |= (((b >> (i + 1)) & 1) ^ ((gray >> i) & 1)) << i
    return {"bin": b}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=4)
