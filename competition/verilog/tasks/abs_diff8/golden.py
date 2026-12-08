from benchlib import comb_batches, random_values

NAME = "abs_diff8"
FAMILY = "abs_diff"
KIND = "comb"
INPUTS = [("a", 8), ("b", 8)]
OUTPUTS = [("d", 8), ("a_lt_b", 1)]


def model(a, b):
    return {"d": abs(a - b), "a_lt_b": int(a < b)}


def batches():
    special = [{"a": a, "b": b} for a, b in ((0, 255), (255, 0), (7, 7), (128, 127))]
    return comb_batches(INPUTS, model, random_values(INPUTS, 9119, 20000, special), bs=16)
