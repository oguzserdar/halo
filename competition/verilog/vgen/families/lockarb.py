"""Fixed-priority arbiter with a lock: a registered grant to the highest-priority requester, kept while `lock` is 1.

A control-logic training family (operations.json, operation locked_priority_arbitration). The machine (who holds the
grant) is built from the parameters (vgen/ctrl.py); the spec describes the arbitration in words, never a state table.
2 or 3 requesters in the train region, 4 in the eval region.
"""

from vgen import ctrl

NAME = "lockarb"
HELDOUT = False
REGIONS = {"train": [2, 3], "eval": [4]}  # requesters


def draw(rng, region):
    return {
        "n": rng.choice(REGIONS[region]),
        "prio": rng.choice(["low", "high"]),
        "lock": rng.choice(["owner", "always"]),
        "idle": rng.choice(["clear", "park"]),
        "out": rng.choice(["onehot", "index"]),
        "reset_low": rng.choice([False, True]),
    }


def _index_width(n):
    return max(1, (n - 1).bit_length())


def machine(p):
    """State: the requester holding the grant, or -1. Input word {req, lock}."""
    n = p["n"]
    scan = range(n) if p["prio"] == "low" else range(n - 1, -1, -1)

    def step(g, a):
        lock, req = a & 1, a >> 1
        if lock and g >= 0 and (p["lock"] == "always" or req >> g & 1):
            return g
        for i in scan:
            if req >> i & 1:
                return i
        return g if p["idle"] == "park" else -1

    if p["out"] == "onehot":
        def out(g):
            return 1 << g if g >= 0 else 0
    else:
        iw = _index_width(n)

        def out(g):
            return (1 << iw | g) if g >= 0 else 0

    return ctrl.minimal(ctrl.machine([-1], step, out, n + 1))


LOCK = {
    "owner": "If `{lk}` is 1 at an edge and the requester holding the grant still has its request bit at 1, it keeps "
    "the grant, whatever the other requests are; if its request bit is 0 the lock has no effect at that edge.",
    "always": "If `{lk}` is 1 at an edge while some requester holds the grant, that requester keeps it, whatever the "
    "requests are (its own included).",
}
IDLE = {
    "clear": "When no grant is kept and no request bit is 1, nobody holds the grant after the edge.",
    "park": "When no grant is kept and no request bit is 1, the grant stays where it is (with the requester that held "
    "it, or with nobody).",
}
OUT = {
    "onehot": "`{g}` is one-hot: bit i is 1 exactly when requester i holds the grant, and `{g}` is all zeros while "
    "nobody does.",
    "index": "`{gv}` is 1 while some requester holds the grant and `{g}` is that requester's number; while nobody "
    "holds it, `{gv}` and `{g}` are 0.",
}
PHRASES = (
    "Behaviour: a fixed-priority arbiter for {n} requesters with a lock input, sequential on the rising edge of "
    "`clk`. Bit i of `{r}` is the request of requester i; requester {top} has the highest priority and the priority "
    "falls with each step towards requester {bottom}. At each rising edge the arbiter decides who holds the grant "
    "until the next edge. {lock} Otherwise the grant goes to the highest-priority requester whose request bit is 1. "
    "{idle} {out} `{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active nobody holds the "
    "grant afterwards, whatever `{lk}` is.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): a bus arbiter with a registered grant shared by "
    "{n} requesters (request i on `{r}[i]`). Without a lock, each edge gives the grant to the requesting line with "
    "the {numw} number. {lock} {idle} {out} Reset `{rst}` (synchronous, active {lvl}) leaves nobody granted.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    r, lk, g, gv = surface.choice([("req", "lock", "gnt", "gnt_valid"), ("request", "hold", "grant", "grant_vld"),
                                   ("rq", "lk", "gr", "gr_v"), ("req_i", "lock_i", "gnt_o", "valid_o")])
    if p["out"] == "onehot":
        outs, width = [(g, n)], n
    else:
        outs, width = [(gv, 1), (g, _index_width(n))], _index_width(n)
    fsm = machine(p)
    lo, hi = 1, 1 << (n - 1)
    low_first = p["prio"] == "low"
    a, b = (hi, lo) if low_first else (lo, hi)  # a: a low-priority request, b: a high-priority one
    ex_in = [(a, 0), (a, 1), (a | b, 1), (b, 1), (a | b, 0), (b, 0), (0, 0), (a, 1)]
    s, ex_out = 0, []
    for req, lock in ex_in:
        s = fsm["next"][s][req << 1 | lock]
        ex_out.append(fsm["out"][s])

    def show(o):
        if p["out"] == "onehot":
            return f"{n}'b{o:0{n}b}"
        return f"({o >> width}, {o & ((1 << width) - 1)})"

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            n=n, r=r, lk=lk, top=0 if low_first else n - 1, bottom=n - 1 if low_first else 0,
            numw="lowest" if low_first else "highest", lock=LOCK[p["lock"]].format(lk=lk), idle=IDLE[p["idle"]],
            out=OUT[p["out"]].format(g=g, gv=gv), rst=rst, lvl=lvl,
        )
        shown = "`" + g + "`" if p["out"] == "onehot" else f"(`{gv}`, `{g}`)"
        steps = ", ".join(f"({n}'b{req:0{n}b}, {lock})" for req, lock in ex_in)
        return (text + f"\n\nExample: just after reset, (`{r}`, `{lk}`) = {steps} at successive rising edges gives "
                + f"{shown} = " + ", ".join(show(o) for o in ex_out) + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(r, n), (lk, 1)], outs, body)
