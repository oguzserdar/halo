from benchlib import comb_batches, random_values

NAME = "sat_add_u8"
FAMILY = "adder"
KIND = "comb"
INPUTS = [("a", 8), ("b", 8)]
OUTPUTS = [("s", 8), ("ovf", 1)]


def model(a, b):
    t = a + b
    return {"s": min(t, 255), "ovf": int(t > 255)}


def batches():
    special = [{"a": a, "b": b} for a, b in ((0, 0), (255, 255), (255, 1), (128, 127), (128, 128), (1, 254))]
    return comb_batches(INPUTS, model, random_values(INPUTS, 8080, 20000, special), bs=16)
