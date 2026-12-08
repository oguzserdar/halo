"""Debouncer: a registered output that takes the input's value once the input has been stable for K samples.

Optionally also a one-cycle pulse when the debounced output rises, falls or changes. Held out: never generated for
training.
"""

from vgen.items import STATE_OUTPUTS, Item, identity

NAME = "debounce"
HELDOUT = True
STABLE = range(2, 9)
EDGES = ("none", "rise", "fall", "both")


def draw(rng, region):
    return {
        "k": rng.choice(STABLE),
        "reset_value": rng.choice([0, 1]),
        "reset_low": rng.choice([False, True]),
        "edge": rng.choice(EDGES),
    }


def _fires(edge, old, new):
    return int(old != new and (edge == "both" or (edge == "rise") == (new == 1)))


def golden_run(p, plan):
    """plan: [(reset_active, sample)] -> [(q, pulse)] after each clock edge."""
    k, q, pulse, hist, out = p["k"], p["reset_value"], 0, [], []
    for reset, x in plan:
        if reset:
            q, pulse, hist = p["reset_value"], 0, []
        else:
            hist = (hist + [x])[-k:]
            new = x if len(hist) == k and all(h == x for h in hist) else q
            pulse = _fires(p["edge"], q, new) if p["edge"] != "none" else 0
            q = new
        out.append((q, pulse))
    return out


def rtl(p, module, ports, bug=None):
    rst, x, q, pl = ports
    k, cw = p["k"], p["k"].bit_length()
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    rv = p["reset_value"] ^ (bug == "reset_value")
    limit = {"count_long": k, "count_short": k - 2}.get(bug, k - 1)
    clear_cnt = "" if bug == "reset_keeps_count" else f" cnt <= {cw}'d0;"
    same = "" if bug == "no_clear" else f"cnt <= {cw}'d0;"
    edge = p["edge"]
    has_pulse = edge != "none"
    if bug == "pulse_edge":
        edge = {"rise": "fall", "fall": "rise", "both": "rise"}[edge]
    fire = {"rise": f"{x}", "fall": f"!{x}", "both": "1'b1"}.get(edge, "")
    pulse_rst = f" {pl} <= 1'b0;" if has_pulse else ""
    pulse_idle = f"      {pl} <= 1'b0;\n" if has_pulse else ""
    pulse_set = f" {pl} <= {fire};" if has_pulse else ""
    if bug == "pulse_level":
        pulse_rst, pulse_idle, pulse_set = "", "", ""
    lines = [
        f"  reg [{cw - 1}:0] cnt;",
        "  always @(posedge clk) begin",
        f"    if ({active}) begin {q} <= 1'b{rv};{clear_cnt}{pulse_rst} end",
        "    else begin",
        pulse_idle + f"      if ({x} == {q}) begin {same} end",
        f"      else if (cnt == {cw}'d{limit}) begin {q} <= {x}; cnt <= {cw}'d0;{pulse_set} end",
        "      else cnt <= cnt + 1'b1;",
        "    end",
        "  end",
    ]
    if bug == "pulse_level":
        # The pulse output shows the debounced level (or its inverse) instead of a one-cycle change pulse.
        lines.append(f"  always @* {pl} = {'!' if edge == 'fall' else ''}{q};")
    outs = f"    output reg {q}" + (f",\n    output reg {pl}" if has_pulse else "")
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {x},\n{outs}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


def bugs(p):
    out = ["count_long", "count_short", "no_clear", "reset_value", "reset_polarity", "reset_keeps_count"]
    return out + (["pulse_edge", "pulse_level"] if p["edge"] != "none" else [])


PULSE = {
    "rise": "goes from 0 to 1",
    "fall": "goes from 1 to 0",
    "both": "changes value (in either direction)",
}

PHRASES = (
    "Behaviour: `{x}` is a noisy input sampled on every rising edge of `clk`. The registered output `{q}` changes to "
    "a value v only on a rising edge at which `{x}` has been sampled as v on {k} consecutive rising edges (this one "
    "included, all since the last reset) while `{q}` was not v; otherwise `{q}` keeps its value. Shorter runs "
    "(glitches) are ignored.{pulse} `{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is "
    "active, `{q}` becomes {rv}{pulse_rst} and every sample taken before is forgotten.",
    "Build a {k}-sample debouncer. On each rising edge of `clk` the circuit samples `{x}`. Output `{q}` (a register) "
    "takes the sampled value v at the edge where the last {k} samples since reset, including the current one, are "
    "all equal to v; at every other edge it holds.{pulse} Reset `{rst}` is synchronous and active {lvl}; it sets "
    "`{q}` to {rv}{pulse_rst} and clears the sample history, so after reset a change needs {k} fresh samples.",
    "Sequential circuit, rising edge of `clk`. `{q}` is a filtered copy of `{x}`: it only switches after the input "
    "has held the new value for {k} consecutive clock edges (the switching edge counts as the last of the {k}; "
    "samples before the last reset do not count).{pulse} `{rst}` (synchronous, active {lvl}) forces `{q}` to {rv}"
    "{pulse_rst} and discards the samples seen so far.",
)


def _example(p, rng):
    """A short trace from reset: a glitch, then a run long enough to switch the output."""
    k, rv = p["k"], p["reset_value"]
    xs = [1 - rv] * (k - 1) + [rv] + [1 - rv] * (k + 1) + [rv] * 2
    outs = golden_run(p, [(1, rng.getrandbits(1))] + [(0, x) for x in xs])
    return xs, outs[1:]


def _plan(p, rng, cycles, reset_on):
    k = p["k"]
    other = 1 - p["reset_value"]

    def interrupted():
        # Reset in the middle of a run that would switch the output: the run must start again from zero.
        return [(1, other)] + [(0, other)] * rng.randrange(1, k) + [(1, other)] + [(0, other)] * (k + 1)

    plan = [(1, rng.getrandbits(1)), (1, rng.getrandbits(1))]
    plan += [(0, rng.getrandbits(1)) for _ in range(rng.randrange(2, 6))] + interrupted()
    v = rng.getrandbits(1)
    while len(plan) < cycles:
        r = rng.random()
        if r < 0.03:
            plan.append((1, rng.getrandbits(1)))
            continue
        if r < 0.08:
            plan += interrupted()
            continue
        v = 1 - v if rng.random() < 0.8 else v
        if r < 0.4:
            run = rng.randrange(1, k)  # a glitch, too short to switch
        elif r < 0.65:
            run = k + rng.choice([-1, 0, 0, 1])
        else:
            run = rng.randrange(k, 2 * k + 3)
        plan += [(0, v)] * run
    return [(reset, x, reset_on if reset else 1 - reset_on) for reset, x in plan[:cycles]]


def build(p, surface, stimulus, module_name):
    ports = surface.choice(
        [("rst", "din", "q", "edge_pulse"), ("reset", "raw", "clean", "changed"), ("clr", "sig_in", "sig_out", "evt")]
    )
    rst, x, q, pl = ports
    if p["reset_low"]:
        rst = rst + "_n"
        ports = (rst, x, q, pl)
    module = module_name(surface, identity(NAME, p))
    k, has_pulse = p["k"], p["edge"] != "none"
    pulse = (
        f" A second registered output `{pl}` is updated on the same edges: it becomes 1 on an edge at which `{q}` "
        f"{PULSE[p['edge']]} and 0 on every other edge, so it is high for one cycle, together with the new `{q}`."
        if has_pulse
        else ""
    )
    xs, outs = _example(p, stimulus)
    trace = (
        f"Example (K = {k}, starting right after a reset edge): `{x}` sampled on successive edges as "
        + " ".join(map(str, xs))
        + f" gives `{q}` after each of those edges = "
        + " ".join(str(o[0]) for o in outs)
        + (f" and `{pl}` = " + " ".join(str(o[1]) for o in outs) if has_pulse else "")
        + "."
    )
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n- input        clk\n"
        f"- input        {rst}\n- input        {x}\n- output       {q}\n"
        + (f"- output       {pl}\n" if has_pulse else "")
        + "\n"
        + surface.choice(PHRASES).format(
            x=x,
            q=q,
            k=k,
            rst=rst,
            rv=p["reset_value"],
            lvl="low" if p["reset_low"] else "high",
            pulse=pulse,
            pulse_rst=f" and `{pl}` to 0" if has_pulse else "",
        )
        + "\n\n"
        + trace
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    reset_on = 0 if p["reset_low"] else 1

    def cycles(n):
        plan = _plan(p, stimulus, n, reset_on)
        res = golden_run(p, [(reset, xv) for reset, xv, _ in plan])
        return [
            ({rst: level, x: xv}, {q: qv, **({pl: pv} if has_pulse else {})})
            for (_, xv, level), (qv, pv) in zip(plan, res, strict=True)
        ]

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(rst, reset_on, "sync"),
        module=module,
        inputs=[(rst, 1), (x, 1)],
        outputs=[(q, 1)] + ([(pl, 1)] if has_pulse else []),
        vectors=cycles(360),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=cycles(3000),
        moore=True,
    )
