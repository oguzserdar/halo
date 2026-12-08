"""Synchronous FIFO occupancy: push and pop requests move a registered count; full, empty and optional almost flags.

A control-logic training family (operations.json, operation fifo_flags, with the hand-written fifo4_flags). The
machine (the count) is built from the parameters (vgen/ctrl.py); the spec describes the rules in words, never a state
table. Depth 2 to 12 in the train region, 13 to 16 in the eval region.
"""

from vgen import ctrl

NAME = "syncfifo"
HELDOUT = False
REGIONS = {"train": range(2, 13), "eval": range(13, 17)}  # depth


def draw(rng, region):
    return {
        "depth": rng.choice(REGIONS[region]),
        "at_full": rng.choice(["refuse", "pass"]),
        "at_empty": rng.choice(["refuse", "pass"]),
        "almost": rng.choice([0, 1, 2]),
        "count": rng.choice([False, True]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """An almost-full margin needs room between empty and full: almost-full and almost-empty must differ from full,
    from empty and from each other at some count. Past depth 12 only the flags (no count) need a bench past
    MAX_CHECKS to catch every table substitution, so a deeper FIFO keeps its count output."""
    return (p["almost"] == 0 or p["depth"] >= 2 * p["almost"] + 2) and (p["count"] or p["depth"] <= 12)


def _cw(p):
    return p["depth"].bit_length()


def machine(p):
    """State: the count. Input word {push, pop}."""
    depth, k = p["depth"], p["almost"]

    def step(c, a):
        push, pop = a >> 1, a & 1
        if push and pop:
            if c == depth:
                return c if p["at_full"] == "pass" else c - 1
            if c == 0:
                return 0 if p["at_empty"] == "pass" else 1
            return c
        if push:
            return min(c + 1, depth)
        if pop:
            return max(c - 1, 0)
        return c

    def out(c):
        flags = [int(c == depth), int(c == 0)]
        if k:
            flags += [int(c >= depth - k), int(c <= k)]
        word = 0
        for f in flags:
            word = word << 1 | f
        return (c << len(flags) | word) if p["count"] else word

    return ctrl.minimal(ctrl.machine([0], step, out, 2))


FULL = {
    "refuse": "When the FIFO is full and both `{pu}` and `{po}` are 1, the push is refused but the pop happens, so the "
    "count falls by 1.",
    "pass": "When the FIFO is full and both `{pu}` and `{po}` are 1, the pop frees a place for the pushed word, so "
    "both happen and the count stays at {d}.",
}
EMPTY = {
    "refuse": "When the FIFO is empty and both `{pu}` and `{po}` are 1, the pop is refused but the push happens, so "
    "the count becomes 1.",
    "pass": "When the FIFO is empty and both `{pu}` and `{po}` are 1, the pushed word passes straight through to the "
    "pop, so both happen and the count stays 0.",
}
PHRASES = (
    "Behaviour: the occupancy tracker of a {d}-entry synchronous FIFO (no data path), sequential on the rising edge "
    "of `clk`. It counts the words held, 0 to {d}. At each rising edge a push (`{pu}` = 1) adds a word and a pop "
    "(`{po}` = 1) removes one; a push into a full FIFO and a pop from an empty one are ignored, and a push and a pop "
    "at the same edge leave the count unchanged when the FIFO is neither full nor empty. {full} {empty} {outs} "
    "`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active the FIFO becomes empty, "
    "whatever `{pu}` and `{po}` are.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): the flag logic of a FIFO with room for {d} "
    "words. Each rising edge applies the requests `{pu}` (push one word) and `{po}` (pop one word) to the number of "
    "words held: an accepted push adds 1, an accepted pop subtracts 1, and fullness is judged on the count before "
    "the edge. Pushing while full does nothing, and so does popping while empty; with both requests and the FIFO "
    "partly filled the count does not change. {full} {empty} {outs} Reset `{rst}` (synchronous, active {lvl}) "
    "empties the FIFO.",
)


def build(p, surface, stimulus, module_name):
    d, k = p["depth"], p["almost"]
    pu, po, cnt, fu, em, af, ae = surface.choice([
        ("push", "pop", "count", "full", "empty", "almost_full", "almost_empty"),
        ("wr_en", "rd_en", "level", "full", "empty", "afull", "aempty"),
        ("put", "get", "used", "is_full", "is_empty", "nearly_full", "nearly_empty"),
        ("we", "re", "cnt", "f", "e", "af", "ae"),
    ])
    flags = [(fu, 1), (em, 1)] + ([(af, 1), (ae, 1)] if k else [])
    outs = ([(cnt, _cw(p))] if p["count"] else []) + flags
    fsm = machine(p)
    ex_in = [2] * (d + 1) + [3, 1, 1, 3, 0, 1]
    s, ex_out = 0, []
    for a in ex_in:
        s = fsm["next"][s][a]
        ex_out.append(fsm["out"][s])
    names = ([cnt] if p["count"] else []) + [n for n, _ in flags]

    def show(o):
        vals = []
        for _, w in reversed(outs):
            vals.append(o & ((1 << w) - 1))
            o >>= w
        return "(" + ", ".join(map(str, reversed(vals))) + ")"

    lines = []
    if p["count"]:
        lines.append(f"`{cnt}` is the number of words held after the latest edge.")
    lines.append(f"`{fu}` is 1 exactly when {d} words are held and `{em}` is 1 exactly when none are.")
    if k:
        lines.append(f"`{af}` is 1 exactly when at least {d - k} words are held, and `{ae}` is 1 exactly when at most "
                     f"{k} {'word is' if k == 1 else 'words are'} held.")

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            d=d, pu=pu, po=po, full=FULL[p["at_full"]].format(pu=pu, po=po, d=d),
            empty=EMPTY[p["at_empty"]].format(pu=pu, po=po), outs=" ".join(lines), rst=rst, lvl=lvl,
        )
        steps = ", ".join(f"({a >> 1}, {a & 1})" for a in ex_in)
        return (text + f"\n\nExample: just after reset, (`{pu}`, `{po}`) = {steps} at successive rising edges gives ("
                + ", ".join(f"`{n}`" for n in names) + ") = " + ", ".join(show(o) for o in ex_out)
                + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(pu, 1), (po, 1)], outs, body)
