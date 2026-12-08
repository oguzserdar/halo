from benchlib import comb_batches, random_values

NAME = "parity_tree16"
FAMILY = "parity"
KIND = "comb"
INPUTS = [("data", 16)]
OUTPUTS = [("parity", 1), ("nib_par", 4)]


def model(data):
    nib = 0
    for i in range(4):
        nib |= (bin((data >> (4 * i)) & 0xF).count("1") & 1) << i
    return {"parity": bin(data).count("1") & 1, "nib_par": nib}


def batches():
    special = [{"data": v} for v in (0x0000, 0xFFFF, 0x8000, 0x0001, 0xAAAA, 0x5555)]
    return comb_batches(INPUTS, model, random_values(INPUTS, 1601, 20000, special), bs=16)
