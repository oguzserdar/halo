from benchlib import comb_batches, exhaustive

NAME = "hamming74_decode"
FAMILY = "hamming"
KIND = "comb"
INPUTS = [("c", 7)]
OUTPUTS = [("d", 4), ("err", 1), ("syn", 3)]


def model(c):
    b = [(c >> i) & 1 for i in range(7)]  # b[k] is Hamming position k+1
    s1 = b[0] ^ b[2] ^ b[4] ^ b[6]
    s2 = b[1] ^ b[2] ^ b[5] ^ b[6]
    s4 = b[3] ^ b[4] ^ b[5] ^ b[6]
    syn = s1 | (s2 << 1) | (s4 << 2)
    if syn:
        b[syn - 1] ^= 1
    d = b[2] | (b[4] << 1) | (b[5] << 2) | (b[6] << 3)
    return {"d": d, "err": int(syn != 0), "syn": syn}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=8)
