from benchlib import comb_batches, exhaustive

NAME = "sevenseg_hex"
FAMILY = "decoder"
KIND = "comb"
INPUTS = [("h", 4)]
OUTPUTS = [("seg", 7)]
# seg bit order {g,f,e,d,c,b,a}, active high; the same table is printed in spec.md.
TABLE = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F, 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71]


def model(h):
    return {"seg": TABLE[h]}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=1)
