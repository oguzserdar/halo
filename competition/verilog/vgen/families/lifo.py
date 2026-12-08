"""LIFO stack: push and pop requests on a small stack of data words; the top word, empty and full are registered.

A control-logic training family (operations.json, operation lifo_stack). The machine (the words held, bottom first) is
built from the parameters (vgen/ctrl.py); the spec describes the stack in words, never a state table. Every legal
shape keeps the bench within MAX_CHECKS: (depth, width) 2x1, 3x1 or 1x2 in the train region, 1x3 in the eval region
(2x2 and 4x1 need more checks than that).
"""

from vgen import ctrl

NAME = "lifo"
HELDOUT = False
SHAPES = {"train": [(2, 1), (3, 1), (1, 2)], "eval": [(1, 3)]}  # (depth, data width)


def draw(rng, region):
    depth, width = rng.choice(SHAPES[region])
    return {
        "depth": depth,
        "w": width,
        "both": rng.choice(["replace", "pop_wins", "push_wins"]),
        "count": rng.choice([False, True]),
        "empty_top": rng.choice(["zero", "last"]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """A one-word stack's count is its full flag: the count output is kept only for deeper stacks. A 3-bit word shown
    while empty needs a bench past MAX_CHECKS to catch every table substitution: refused."""
    return (p["depth"] > 1 or not p["count"]) and not (p["w"] == 3 and p["empty_top"] == "last")


def machine(p):
    """State (the words held bottom first, the word shown while empty). Input word {push, pop, din}. The word shown
    while empty is kept as 0 while words are held, where no output can show it."""
    depth, w = p["depth"], p["w"]

    def words_after(s, a):
        din, pop, push = a & ((1 << w) - 1), a >> w & 1, a >> (w + 1) & 1
        if push and pop:
            if p["both"] == "replace":
                return s[:-1] + (din,) if s else (din,)
            if p["both"] == "pop_wins":
                return s[:-1]
            return s + (din,) if len(s) < depth else s
        if push:
            return s + (din,) if len(s) < depth else s
        if pop:
            return s[:-1]
        return s

    def step(state, a):
        s, last = state
        new = words_after(s, a)
        if new:
            return (new, 0)
        return (new, s[-1] if s and p["empty_top"] == "last" else last)

    def out(state):
        s, last = state
        word = (s[-1] if s else last) << 2 | int(not s) << 1 | int(len(s) == depth)
        return (len(s) << (w + 2) | word) if p["count"] else word

    return ctrl.minimal(ctrl.machine([((), 0)], step, out, w + 2))


BOTH = {
    "replace": "If `{pu}` and `{po}` are both 1 at an edge, the top word is replaced by `{d}` (a pop and a push at "
    "once, so the number of words does not change); on an empty stack this is a plain push.",
    "pop_wins": "If `{pu}` and `{po}` are both 1 at an edge, only the pop is done: `{d}` is not stored (and nothing "
    "changes on an empty stack).",
    "push_wins": "If `{pu}` and `{po}` are both 1 at an edge, only the push is done: the pop request is ignored (and "
    "nothing changes on a full stack).",
}
EMPTY = {
    "zero": "while the stack is empty it shows 0",
    "last": "while the stack is empty it shows the word most recently removed by a pop (0 after reset)",
}
PHRASES = (
    "Behaviour: a last-in first-out stack of {depth} {wordw}, sequential on the rising edge of `clk`. At an edge with "
    "`{pu}` = 1 and `{po}` = 0, `{d}` is pushed on top of the stack if it holds fewer than {depth} words (a push onto "
    "a full stack is ignored). At an edge with `{po}` = 1 and `{pu}` = 0 the top word is removed if there is one (a "
    "pop from an empty stack is ignored). {both} `{top}` shows the word on top of the stack; {empty_s}. `{em}` is 1 "
    "exactly when the stack holds no word and `{fu}` exactly when it holds {depth}.{cnt} `{rst}` "
    "is a synchronous reset, active {lvl}: on a rising edge where it is active the stack becomes empty.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): a stack with room for {depth} {wordw}. "
    "Requests are sampled at each rising edge: a push (`{pu}`) stores `{d}` as the new top word unless the stack is "
    "full; a pop (`{po}`) discards the top word unless the stack is empty, so the word stored before it becomes the "
    "top again. {both} Outputs: `{top}` is the current top word ({empty_s}), `{em}` = 1 when it is "
    "empty, `{fu}` = 1 when it is full.{cnt} Reset `{rst}` (synchronous, active {lvl}) empties the stack.",
)


def build(p, surface, stimulus, module_name):
    depth, w = p["depth"], p["w"]
    pu, po, d, top, em, fu, cnt = surface.choice([
        ("push", "pop", "din", "top", "empty", "full", "count"),
        ("psh", "pp", "data_in", "tos", "is_empty", "is_full", "depth_used"),
        ("put", "take", "d", "q", "empty", "full", "level"),
        ("push_i", "pop_i", "wdata", "rdata", "empty_o", "full_o", "count_o"),
    ])
    outs = ([(cnt, depth.bit_length())] if p["count"] else []) + [(top, w), (em, 1), (fu, 1)]
    ins = [(pu, 1), (po, 1), (d, w)]
    fsm = machine(p)
    mx = (1 << w) - 1
    plan = [(1, 0, mx), (1, 0, 0), (1, 0, 1 % (mx + 1)), (1, 1, mx), (0, 1, 0), (0, 1, 0), (0, 1, 0), (1, 1, mx)]
    s, rows = 0, []
    for u, o, v in plan:
        s = fsm["next"][s][u << (w + 1) | o << w | v]
        word = fsm["out"][s]
        vals = [word >> 2 & mx, word >> 1 & 1, word & 1]
        if p["count"]:
            vals = [word >> (w + 2)] + vals
        rows.append("(" + ", ".join(map(str, vals)) + ")")
    names = ([cnt] if p["count"] else []) + [top, em, fu]

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            depth=depth, wordw=f"{w}-bit word{'s' if depth > 1 else ''}", pu=pu, po=po, d=d, top=top, em=em, fu=fu,
            both=BOTH[p["both"]].format(pu=pu, po=po, d=d), rst=rst, lvl=lvl,
            cnt=f" `{cnt}` is the number of words held." if p["count"] else "",
            empty_s=EMPTY[p["empty_top"]].format(top=top),
        )
        steps = ", ".join(f"({u}, {o}, {v})" for u, o, v in plan)
        return (text + f"\n\nExample: just after reset, (`{pu}`, `{po}`, `{d}`) = {steps} at successive rising edges "
                f"gives (" + ", ".join(f"`{n}`" for n in names) + ") = " + ", ".join(rows) + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", ins, outs, body)
