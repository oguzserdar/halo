"""Golden model: 8-input priority encoder, highest index wins."""

NAME = "priority_encoder8"
FAMILY = "encoder"
KIND = "comb"
INPUTS = [("req", 8)]
OUTPUTS = [("idx", 3), ("valid", 1)]


def model(req):
    for i in range(7, -1, -1):
        if req >> i & 1:
            return {"idx": i, "valid": 1}
    return {"idx": 0, "valid": 0}


def batches():
    # Exhaustive: 256 inputs in 16 checks; check b holds every value whose low nibble is b, so each check spans all
    # priority levels and a constant output cannot pass whole checks.
    for b in range(16):
        yield [({"req": v}, model(v)) for v in range(b, 256, 16)]
