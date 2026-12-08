from benchlib import comb_batches, exhaustive

NAME = "hamming74_encode"
FAMILY = "hamming"
KIND = "comb"
INPUTS = [("d", 4)]
OUTPUTS = [("c", 7)]


def bit(v, i):
    return (v >> i) & 1


def model(d):
    d0, d1, d2, d3 = (bit(d, i) for i in range(4))
    p1, p2, p4 = d0 ^ d1 ^ d3, d0 ^ d2 ^ d3, d1 ^ d2 ^ d3
    word = [p1, p2, d0, p4, d1, d2, d3]  # c[0] .. c[6]
    return {"c": sum(b << i for i, b in enumerate(word))}


def batches():
    return comb_batches(INPUTS, model, exhaustive(INPUTS), bs=1)
