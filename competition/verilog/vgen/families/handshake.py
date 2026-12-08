"""Valid/ready handshake buffer: a one- or two-entry register stage between a valid/ready producer and consumer.

A control-logic training family (operations.json, operation valid_ready_buffer). The machine (occupancy and the stored
words) is built from the parameters (vgen/ctrl.py); the spec describes the protocol, never a state table.
"""

from vgen import ctrl

NAME = "handshake"
HELDOUT = False
SHAPES = {"train": [(1, 1), (1, 2), (2, 1)], "eval": [(1, 3)]}  # (depth, data width)
# Data shown while empty. The eval region keeps only the shapes whose bench fits MAX_CHECKS: depth 1 width 3 hold
# and depth 2 width 2 need more checks than that to catch every substitution.
EMPTY_MODES = {"train": ["zero", "hold"], "eval": ["zero"]}


def draw(rng, region):
    depth, width = rng.choice(SHAPES[region])
    return {
        "depth": depth,
        "w": width,
        "empty_data": rng.choice(EMPTY_MODES[region]),
        "reset_low": rng.choice([False, True]),
    }


def machine(p):
    """State (stored words oldest first, last word that left). Input word {in_valid, in_data, out_ready}.

    The last word is shown only while the buffer is empty, and the buffer empties only by a removal, which replaces
    it. So while words are held it cannot affect any output, and the state keeps 0 there instead: otherwise every
    held configuration repeats once per possible last word, which multiplied the hold-mode machine (depth 1, width 3:
    72 states instead of 16; depth 2, width 2: 84 instead of 24)."""
    depth, w = p["depth"], p["w"]

    def step(s, a):
        words, last = s
        ready_out = a & 1
        data = a >> 1 & ((1 << w) - 1)
        valid_in = a >> (w + 1) & 1
        words = list(words)
        popped = bool(words) and ready_out
        accept = valid_in and len(words) < depth  # in_ready is "not full", decided before the edge
        if popped:
            last = words.pop(0) if p["empty_data"] == "hold" else (words.pop(0), 0)[1]
        if accept:
            words.append(data)
        return (tuple(words), 0 if words else last)

    def out(s):
        words, last = s
        shown = words[0] if words else (last if p["empty_data"] == "hold" else 0)
        return (int(len(words) < depth) << (w + 1)) | (int(bool(words)) << w) | shown

    return ctrl.machine([((), 0)], step, out, w + 2)


EMPTY = {
    "zero": "While the buffer is empty `{od}` is 0.",
    "hold": "While the buffer is empty `{od}` keeps the last word that left it (0 after reset).",
}
PHRASES = (
    "Behaviour: a {depth}-entry first-in first-out buffer between a producer and a consumer using a valid/ready "
    "handshake, sequential on the rising edge of `clk`. A word moves when valid and ready are both 1 at a rising edge. "
    "Input side: `{ir}` is 1 exactly when {room_is}; at an edge where `{iv}` and `{ir}` are both 1, `{idt}` is "
    "stored. Output side: `{ov}` is 1 exactly when the buffer holds a word, and `{od}` is the "
    "oldest word held; at an edge where `{ov}` and `{ordy}` are both 1, that word leaves. {both} {empty} "
    "`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active the buffer becomes empty.",
    "Sequential circuit (rising edge of `clk`, synchronous controls). It is a register stage of {depth} word(s) of "
    "{w} bits with valid/ready flow control on both sides. `{ir}` = 1 when there is room ({room_held}); `{ov}` = 1 "
    "when at least one word is held, with the oldest on `{od}`. At each edge: if `{ov}` and `{ordy}` are 1 the "
    "oldest word is removed; if `{iv}` and `{ir}` are 1, `{idt}` is appended. {both} All outputs depend "
    "only on the contents after the latest edge (no combinational path from any input). {empty} Reset `{rst}` "
    "(synchronous, active {lvl}) empties the buffer.",
)
ROOM = {1: ("the buffer is empty", "no word held"),
        2: ("the buffer holds fewer than 2 words", "fewer than 2 words held")}
# What happens when both sides want to move a word at one edge. Only the two-entry buffer can do both: the one-entry
# buffer is either empty (nothing leaves) or full (`{ir}` is 0, nothing enters).
BOTH = {
    1: "With one entry a word never enters and leaves at the same edge: while a word is held `{ir}` is 0, also at the "
    "edge where that word leaves, so the next word can enter at the following edge at the earliest.",
    2: "Both moves can happen at the same edge, but `{ir}` depends only on how many words are held before the edge, "
    "never on `{ordy}`.",
}


def build(p, surface, stimulus, module_name):
    iv, idt, ordy, ir, ov, od = surface.choice([
        ("in_valid", "in_data", "out_ready", "in_ready", "out_valid", "out_data"),
        ("s_valid", "s_data", "m_ready", "s_ready", "m_valid", "m_data"),
        ("up_vld", "up_dat", "dn_rdy", "up_rdy", "dn_vld", "dn_dat"),
        ("iv", "id", "ordy", "irdy", "ov", "od"),
    ])
    w = p["w"]
    ins = [(iv, 1), (idt, w), (ordy, 1)]
    outs = [(ir, 1), (ov, 1), (od, w)]
    fsm = machine(p)
    plan = [(1, 1, 0), (1, 2 % (1 << w), 0), (0, 0, 1), (1, 3 % (1 << w), 1), (0, 0, 1), (0, 0, 0)]
    s, rows = 0, []
    for v, d, r in plan:
        s = fsm["next"][s][v << (w + 1) | d << 1 | r]
        o = fsm["out"][s]
        rows.append(f"({o >> (w + 1)}, {o >> w & 1}, {o & ((1 << w) - 1)})")

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            depth=p["depth"], w=w, iv=iv, idt=idt, ordy=ordy, ir=ir, ov=ov, od=od, rst=rst, lvl=lvl,
            empty=EMPTY[p["empty_data"]].format(od=od), both=BOTH[p["depth"]].format(ir=ir, ordy=ordy),
            room_is=ROOM[p["depth"]][0], room_held=ROOM[p["depth"]][1],
        )
        steps = ", ".join(f"({v}, {d}, {r})" for v, d, r in plan)
        return (text + f"\n\nExample: just after reset, (`{iv}`, `{idt}`, `{ordy}`) = {steps} at successive rising "
                f"edges gives (`{ir}`, `{ov}`, `{od}`) = {', '.join(rows)} after those edges.")

    # The two-entry buffer has many states; a shorter random walk leaves room for the appended distinguishing words.
    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", ins, outs, body, cycles=240)
