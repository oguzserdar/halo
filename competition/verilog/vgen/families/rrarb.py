"""Round-robin arbiter: N request lines, a registered grant, and a priority order that rotates past each grant.

A control-logic training family (operations.json, operation round_robin_arbitration). The machine (the grant and
the requester with the highest priority) is built from the parameters (vgen/ctrl.py); the spec describes the
arbitration in words, never a state table. 2 to 4 requesters in the train region, 5 in the eval region.
"""

from vgen import ctrl

NAME = "rrarb"
HELDOUT = False
REGIONS = {"train": [2, 3, 4], "eval": [5]}  # requesters


def draw(rng, region):
    return {
        "n": rng.choice(REGIONS[region]),
        "mode": rng.choice(["rotate", "hold"]),
        "idle": rng.choice(["clear", "park"]),
        "order": rng.choice(["up", "down"]),
        "start": rng.choice(["first", "last"]),
        "out": rng.choice(["onehot", "index"]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """With two requesters the circular order up and down is the same order: only "up" is kept."""
    return p["n"] > 2 or p["order"] == "up"


def _index_width(n):
    return max(1, (n - 1).bit_length())


def machine(p):
    """State (granted requester or -1, requester with the highest priority at the next arbitration)."""
    n, d = p["n"], 1 if p["order"] == "up" else -1

    def step(s, req):
        g, top = s
        if p["mode"] == "hold" and g >= 0 and req >> g & 1:
            return s
        for k in range(n):
            i = (top + d * k) % n
            if req >> i & 1:
                return (i, (i + d) % n)
        return s if p["idle"] == "park" else (-1, top)

    if p["out"] == "onehot":
        def out(s):
            return 1 << s[0] if s[0] >= 0 else 0
    else:
        iw = _index_width(n)

        def out(s):
            return (1 << iw | s[0]) if s[0] >= 0 else 0

    start = 0 if p["start"] == "first" else n - 1
    return ctrl.minimal(ctrl.machine([(-1, start)], step, out, n))


MODE = {
    "rotate": "Every edge is a fresh arbitration, the requester holding the grant included: ",
    "hold": "If the requester holding the grant still has its request bit at 1 at an edge, it keeps the grant and the "
    "priority order does not change. Otherwise ",
}
IDLE = {
    "clear": "If no request bit is 1 at an edge (and no grant is kept), nobody holds the grant after that edge and the "
    "priority order does not change.",
    "park": "If no request bit is 1 at an edge (and no grant is kept), the grant stays where it is (with the "
    "requester that held it, or with nobody) and the priority order does not change.",
}
OUT = {
    "onehot": "`{g}` is one-hot: bit i is 1 exactly when requester i holds the grant, and `{g}` is all zeros while "
    "nobody does.",
    "index": "`{gv}` is 1 while some requester holds the grant and `{g}` is that requester's number; while nobody "
    "holds it, `{gv}` and `{g}` are 0.",
}
PHRASES = (
    "Behaviour: a round-robin arbiter for {n} requesters, sequential on the rising edge of `clk`. Bit i of `{r}` is "
    "the request of requester i. At each rising edge the arbiter decides who holds the grant until the next edge. "
    "{mode}the requesters are scanned in circular {dirw} order of their numbers, starting with the one that has the "
    "highest priority, and the first whose request bit is 1 receives the grant. After requester i receives a grant "
    "this way, requester {after} has the highest priority at the next arbitration. {idle} {out} `{rst}` is a "
    "synchronous reset, active {lvl}: on a rising edge where it is active nobody holds the grant afterwards and "
    "requester {start} has the highest priority, as just after reset.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): a fair arbiter shared by {n} requesters, "
    "request i on `{r}[i]`, with a registered grant. Priority rotates: the requester granted by an arbitration "
    "drops to the lowest priority, and requester {after} rises to the highest. {mode}scanning from the "
    "highest-priority requester in {dirw} circular order, the first one requesting gets the grant. {idle} {out} Reset `{rst}` (synchronous, active {lvl}) leaves nobody granted, "
    "with requester {start} at the highest priority.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    r, g, gv = surface.choice([("req", "gnt", "gnt_valid"), ("request", "grant", "grant_vld"),
                               ("rq", "gr", "gr_v"), ("req_i", "gnt_o", "valid_o")])
    if p["out"] == "onehot":
        outs, width = [(g, n)], n
    else:
        outs, width = [(gv, 1), (g, _index_width(n))], _index_width(n)
    fsm = machine(p)
    ex_in = [stimulus.randrange(1, 1 << n) for _ in range(5)] + [0] + [(1 << n) - 1] * 3
    s, ex_out = 0, []
    for a in ex_in:
        s = fsm["next"][s][a]
        ex_out.append(fsm["out"][s])
    after = f"i+1 (wrapping from {n - 1} to 0)" if p["order"] == "up" else f"i-1 (wrapping from 0 to {n - 1})"

    def show(o):
        if p["out"] == "onehot":
            return f"{n}'b{o:0{n}b}"
        return f"({o >> width}, {o & ((1 << width) - 1)})"

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            n=n, r=r, mode=MODE[p["mode"]], dirw="increasing" if p["order"] == "up" else "decreasing",
            after=after, idle=IDLE[p["idle"]], out=OUT[p["out"]].format(g=g, gv=gv), rst=rst, lvl=lvl,
            start=0 if p["start"] == "first" else n - 1,
        )
        shown = "`" + g + "`" if p["out"] == "onehot" else f"(`{gv}`, `{g}`)"
        return (text + f"\n\nExample: just after reset, `{r}` = " + ", ".join(f"{n}'b{a:0{n}b}" for a in ex_in)
                + f" at successive rising edges gives {shown} = " + ", ".join(show(o) for o in ex_out)
                + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(r, n)], outs, body)
