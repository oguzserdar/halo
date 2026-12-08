"""One-shot pulse stretcher: a trigger sampled at a rising edge holds a busy output high for exactly K cycles,
retriggerable or not, with an optional one-cycle done pulse and a synchronous reset.

Validation family: never generated for training and never in the official eval (operations.json, split val).
"""

from vgen.items import STATE_OUTPUTS, Item, identity, spec_ports

NAME = "oneshot"
HELDOUT = True  # never generated for training
LENGTHS = range(2, 13)


def draw(rng, region):
    return {
        "k": rng.choice(LENGTHS),
        "retrigger": rng.choice([False, True]),
        "done": rng.choice([False, True]),
        "reset_low": rng.choice([False, True]),
    }


def golden_run(p, plan):
    """plan: [(reset_active, trig)] -> [(busy, done)] after each clock edge."""
    k, cnt, done, out = p["k"], 0, 0, []
    for reset, trig in plan:
        if reset:
            cnt, done = 0, 0
        elif trig and (p["retrigger"] or cnt == 0):
            cnt, done = k, 0
        elif cnt:
            cnt, done = cnt - 1, int(cnt == 1)
        else:
            done = 0
        out.append((int(cnt != 0), done))
    return out


def rtl(p, module, ports, bug=None):
    rst, trig, busy, done = ports
    k = {"len_long": p["k"] + 1, "len_short": p["k"] - 1}.get(bug, p["k"])
    cw = (p["k"] + 1).bit_length()
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    retrigger = p["retrigger"] != (bug == "retrigger_flip")
    fire = f"{trig} && !t_q" if bug == "trig_edge" else trig
    accept = fire if retrigger else f"{fire} && cnt == {cw}'d0"
    clear = "" if bug == "reset_keeps_count" else f" cnt <= {cw}'d0;"
    last = f"{cw}'d2" if bug == "done_early" else f"{cw}'d1"
    lines = [
        f"  reg [{cw - 1}:0] cnt;",
        "  reg d_q;",
        "  reg t_q;",
        "  reg b_q;",
        "  always @(posedge clk) begin",
        f"    if ({active}) begin{clear} d_q <= 1'b0; t_q <= 1'b0; end",
        "    else begin",
        f"      d_q <= 1'b0;\n      t_q <= {trig};",
        f"      if ({accept}) cnt <= {cw}'d{k};",
        f"      else if (cnt != {cw}'d0) begin cnt <= cnt - 1'b1; if (cnt == {last}) d_q <= 1'b1; end",
        "    end",
        "  end",
    ]
    if bug == "busy_late":
        lines += ["  always @(posedge clk) b_q <= (cnt != 0);", f"  assign {busy} = b_q;"]
    else:
        lines.append(f"  assign {busy} = (cnt != {cw}'d0);")
    outs = f"    output {busy}"
    if p["done"]:
        lines.append(f"  assign {done} = d_q;")
        outs += f",\n    output {done}"
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {trig},\n{outs}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


def bugs(p):
    out = ["len_long", "len_short", "retrigger_flip", "reset_polarity", "trig_edge", "busy_late", "reset_keeps_count"]
    return out + (["done_early"] if p["done"] else [])


RETRIGGER = {
    True: "A trigger is accepted at every rising edge where `{t}` is 1, even while `{b}` is already 1; accepting it "
    "restarts the full {k}-cycle period.",
    False: "A trigger is accepted only at a rising edge where `{t}` is 1 and `{b}` is 0 just before that edge; while "
    "`{b}` is 1, `{t}` is ignored (holding `{t}` at 1 starts a new period as soon as the old one has ended).",
}
DONE = (
    " `{d}` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `{b}` drops "
    "to 0), and 0 otherwise; a period that is restarted by a new trigger does not end."
)
PHRASES = (
    "Behaviour: sequential, rising edge of `clk`. `{b}` goes to 1 after the rising edge at which a trigger is "
    "accepted and stays 1 for exactly {k} clock cycles (the {k} edges starting with that one), then returns to 0. "
    "{retrig}{done} `{r}` is a synchronous reset, active {lvl}: on a rising edge where it is active, `{b}` "
    "becomes 0{done_rst} and any period in progress is abandoned.",
    "Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of "
    "{k} cycles: after an edge that accepts a trigger, `{b}` reads 1 for the next {k} observations (counting the one "
    "right after that edge) and 0 after that unless another trigger is accepted. {retrig}{done} Reset `{r}` is "
    "synchronous and active {lvl}; it clears `{b}`{done_rst} at the next rising edge.",
)


def _plan(p, rng, cycles):
    """[(reset_active, trig)]: idle gaps, single-cycle triggers, held triggers, triggers mid-period, rare resets."""
    k = p["k"]
    plan = [(1, rng.randrange(2)), (1, rng.randrange(2))]
    while len(plan) < cycles:
        r = rng.random()
        if r < 0.05:
            plan.append((1, rng.randrange(2)))
        elif r < 0.35:
            plan.append((0, 1))
        elif r < 0.55:
            plan += [(0, 1)] * rng.randrange(2, 2 * k + 4)  # often held past the end of a period
        elif r < 0.75:
            plan += [(0, 1)] + [(0, 0)] * rng.randrange(1, k) + [(0, 1)]
        # Every segment ends idle, mostly long enough for the period to end, so busy and idle cycles are balanced.
        plan += [(0, 0)] * rng.randrange(max(1, k - 2), 2 * k + 3)
    return plan[:cycles]


def build(p, surface, stimulus, module_name):
    ports = surface.choice([("rst", "trig", "busy", "done"), ("reset", "start", "active", "fin"),
                            ("clr", "go", "pulse", "end_p"), ("rst", "a", "q", "z")])
    rst, trig, busy, done = ports
    if p["reset_low"]:
        rst = rst + "_n"
        ports = (rst, trig, busy, done)
    module = module_name(surface, identity(NAME, p))
    lvl = "low" if p["reset_low"] else "high"
    k = p["k"]
    ex_plan = [(0, 0), (0, 1)] + [(0, 0)] * (k + 1)
    ex_out = golden_run(p, ex_plan)
    example = (
        f"Example: just after reset, with `{trig}` = " + ", ".join(str(t) for _, t in ex_plan)
        + f" at successive rising edges, `{busy}` = " + ", ".join(str(b) for b, _ in ex_out)
        + (f" and `{done}` = " + ", ".join(str(d) for _, d in ex_out) if p["done"] else "")
        + " after those edges."
    )
    outs = [(busy, 1)] + ([(done, 1)] if p["done"] else [])
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", [(rst, 1), (trig, 1)], outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            b=busy, k=k, r=rst, lvl=lvl,
            retrig=RETRIGGER[p["retrigger"]].format(t=trig, b=busy, k=k),
            done=DONE.format(d=done, b=busy) if p["done"] else "",
            done_rst=f" and `{done}` becomes 0" if p["done"] else "",
        )
        + "\n\n"
        + example
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    on = 0 if p["reset_low"] else 1

    def cycles(n):
        plan = _plan(p, stimulus, n)
        res = golden_run(p, plan)
        return [
            ({rst: on if r else 1 - on, trig: t}, {busy: b, **({done: d} if p["done"] else {})})
            for (r, t), (b, d) in zip(plan, res, strict=True)
        ]

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(rst, on, "sync"),
        module=module,
        inputs=[(rst, 1), (trig, 1)],
        outputs=outs,
        vectors=cycles(360),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=cycles(3000),
        moore=True,
    )
