from benchlib import comb_batches

NAME = "bcd_increment2"
FAMILY = "bcd"
KIND = "comb"
INPUTS = [("bcd", 8)]
OUTPUTS = [("next", 8), ("carry", 1)]


def model(bcd):
    n = (bcd >> 4) * 10 + (bcd & 0xF) + 1
    carry = int(n == 100)
    n %= 100
    return {"next": ((n // 10) << 4) | (n % 10), "carry": carry}


def batches():
    # Only valid BCD inputs (00..99). Check k holds the ten values whose low digit is k.
    values = [{"bcd": (t << 4) | u} for t in range(10) for u in range(10)]
    return comb_batches(INPUTS, model, values, nb=10, bs=10, key=lambda ins: ins["bcd"] & 0xF)
