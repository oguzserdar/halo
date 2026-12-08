"""Four-phase handshake initiator: a start request raises `req`, which falls after `ack` rises; the cycle ends when
`ack` falls. `ack` may pass through synchronizer flops first.

A control-logic training family (operations.json, operation four_phase_handshake). The machine (phase, setup wait,
synchronizer contents, a remembered start) is built from the parameters (vgen/ctrl.py); the spec describes the
protocol in words, never a state table. 0 to 2 synchronizer flops in the train region, 3 in the eval region.
"""

from vgen import ctrl

NAME = "fourphase"
HELDOUT = False
REGIONS = {"train": [0, 1, 2], "eval": [3]}  # synchronizer flops on ack


def draw(rng, region):
    return {
        "sync": rng.choice(REGIONS[region]),
        "setup": rng.choice([0, 1]),
        "status": rng.choice(["none", "done", "busy"]),
        "queue": rng.choice([False, True]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """Three synchronizer flops with a remembered start give a machine past the substitution budget (vgen/ctrl.py)."""
    return not (p["sync"] == 3 and p["queue"])


def machine(p):
    """State (phase, synchronizer bits newest first, start remembered, completed at the latest edge). Phases: I idle,
    S setup cycle, R req high waiting for ack, F req low waiting for ack to fall. Input word {start, ack}."""
    k = p["sync"]

    def step(s, a):
        phase, pipe, pending, _ = s
        start, ack = a >> 1, a & 1
        seen = pipe[-1] if k else ack  # the ack value the controller acts on at this edge
        pipe = ((ack,) + pipe[:-1]) if k else ()
        done = 0
        if phase == "I":
            if start or pending:
                phase, pending = ("S" if p["setup"] else "R"), 0
        else:
            pending = int(p["queue"] and (pending or start))
            if phase == "S":
                phase = "R"
            elif phase == "R" and seen:
                phase = "F"
            elif phase == "F" and not seen:
                phase, done = "I", 1
        return (phase, pipe, pending, done)

    def out(s):
        phase, _, _, done = s
        req = int(phase == "R")
        if p["status"] == "none":
            return req
        return req << 1 | (done if p["status"] == "done" else int(phase != "I"))

    return ctrl.minimal(ctrl.machine([("I", (0,) * k, 0, 0)], step, out, 2))


SYNC = {
    0: "The controller acts on `{ack}` as sampled at each edge.",
    1: "`{ack}` comes from another clock domain and first passes through one flip-flop clocked by `clk`: at each edge "
    "the controller acts on the value that flip-flop holds, which is `{ack}` as sampled at the previous edge (0 "
    "after reset).",
    2: "`{ack}` comes from another clock domain and first passes through a two-flip-flop synchronizer clocked by "
    "`clk`: at each edge the controller acts on the value of the second flip-flop, which is `{ack}` as sampled two "
    "edges earlier (both flip-flops are 0 after reset).",
    3: "`{ack}` comes from another clock domain and first passes through a chain of three flip-flops clocked by "
    "`clk`: at each edge the controller acts on the value of the last one, which is `{ack}` as sampled three edges "
    "earlier (all three are 0 after reset).",
}
SETUP = {
    0: "When a transfer starts at an edge, `{req}` is 1 from that edge on.",
    1: "When a transfer starts at an edge, the controller first waits one cycle (data setup, `{req}` still 0) and "
    "raises `{req}` at the edge after.",
}
STATUS = {
    "none": "",
    "done": " `{st}` is 1 for the one cycle after the edge that ends a transfer, and 0 otherwise.",
    "busy": " `{st}` is 1 from the edge that starts a transfer up to the edge that ends it (0 again after that edge), "
    "and 0 while idle.",
}
QUEUE = {
    False: "`{start}` is looked at only while idle; a `{start}` during a transfer is ignored.",
    True: "A `{start}` seen at any edge during a transfer is remembered (once, however many times it is seen) and "
    "starts the next transfer at the first edge after the controller is idle again.",
}
PHRASES = (
    "Behaviour: the initiating side of a four-phase (return-to-zero) req/ack handshake, sequential on the rising "
    "edge of `clk`. While idle, `{req}` is 0; a transfer starts at an edge where `{start}` is 1. {setup} While "
    "`{req}` is 1 the controller waits for the acknowledge: at the first edge where it sees ack = 1, `{req}` "
    "returns to 0. It then waits for the acknowledge to return to 0: the edge where it sees ack = 0 ends the "
    "transfer and the controller is idle again after it. {sync} {queue}{status} `{rst}` is a synchronous reset, "
    "active {lvl}: on a rising edge where it is active the controller becomes idle and forgets everything it saw.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): a four-phase handshake master. The four phases "
    "are: raise `{req}`; wait for the acknowledge to rise and drop `{req}` at that edge; wait for the acknowledge to "
    "fall, which completes the transfer at that edge; idle. Transfers are started by `{start}` = 1 at an edge while "
    "idle. {setup} {sync} {queue}{status} Reset `{rst}` (synchronous, active {lvl}) returns the controller to idle, "
    "with no remembered request.",
)


def build(p, surface, stimulus, module_name):
    start, ack, req, st = surface.choice([("start", "ack", "req", "status"), ("go", "ack_in", "req_out", "flag"),
                                          ("send", "a", "r", "s"), ("kick", "ack_i", "req_o", "stat_o")])
    st = {"done": {"status": "done", "flag": "done_o", "s": "d", "stat_o": "done"},
          "busy": {"status": "busy", "flag": "busy_o", "s": "b", "stat_o": "busy"}}.get(p["status"], {}).get(st, st)
    outs = [(req, 1)] + ([(st, 1)] if p["status"] != "none" else [])
    fsm = machine(p)
    ex_in = [(1, 0), (0, 0), (1, 1), (0, 1), (0, 1), (0, 0), (0, 0), (0, 0), (0, 0), (1, 0), (0, 0)]
    s, ex_out = 0, []
    for a, b in ex_in:
        s = fsm["next"][s][a << 1 | b]
        ex_out.append(fsm["out"][s])

    def show(o):
        return str(o) if p["status"] == "none" else f"({o >> 1}, {o & 1})"

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            req=req, start=start, setup=SETUP[p["setup"]].format(req=req), sync=SYNC[p["sync"]].format(ack=ack),
            queue=QUEUE[p["queue"]].format(start=start), status=STATUS[p["status"]].format(st=st), rst=rst, lvl=lvl,
        )
        shown = f"`{req}`" if p["status"] == "none" else f"(`{req}`, `{st}`)"
        steps = ", ".join(f"({a}, {b})" for a, b in ex_in)
        return (text + f"\n\nExample: just after reset, (`{start}`, `{ack}`) = {steps} at successive rising edges "
                f"gives {shown} = " + ", ".join(show(o) for o in ex_out) + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(start, 1), (ack, 1)], outs, body)
