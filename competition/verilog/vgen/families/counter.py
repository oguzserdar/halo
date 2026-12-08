"""Modulo-M up or down counter with enable, synchronous reset and a one-cycle wrap/terminal-count tick."""

from vgen.items import STATE_OUTPUTS, Item, identity, spec_ports

NAME = "counter"
HELDOUT = False
REGIONS = {"train": range(3, 13), "eval": range(13, 41)}


def draw(rng, region):
    return {
        "m": rng.choice(REGIONS[region]),
        "dir": rng.choice(["up", "down"]),
        "reset_low": rng.choice([False, True]),
        "tick": rng.choice(["wrapped", "terminal"]),
    }


def _consts(m, direction):
    """(reset value, terminal value, value loaded after the terminal value)."""
    return (0, m - 1, 0) if direction == "up" else (m - 1, 0, m - 1)


def _step(p, state, reset, en):
    """One rising edge: (count, wrapped) -> (count, wrapped)."""
    cnt, _ = state
    start, term, load = _consts(p["m"], p["dir"])
    if reset:
        return start, 0
    last = cnt == term
    if en:
        cnt = load if last else (cnt + 1 if p["dir"] == "up" else cnt - 1)
    return cnt, int(bool(en) and last)


def golden_run(p, plan):
    """plan: [(reset_active, en)] -> [(count, tick)] after each edge."""
    term = _consts(p["m"], p["dir"])[1]
    state, out = (0, 0), []
    for reset, en in plan:
        state = _step(p, state, reset, en)
        out.append((state[0], state[1] if p["tick"] == "wrapped" else int(state[0] == term)))
    return out


def rtl(p, module, ports, bug=None):
    m = p["m"]
    w = (m - 1).bit_length()
    rst, en, q, tick = ports
    direction = p["dir"]
    start = _consts(m, direction)[0]
    if bug == "reset_value":
        start = 1 if direction == "up" else m - 2
    if bug == "dir_flip":
        direction = "down" if direction == "up" else "up"
    _, term, load = _consts(m, direction)
    if bug == "early_wrap":
        if direction == "up":
            term = m - 2
        else:
            load = m - 2
    op = "+" if direction == "up" else "-"
    nxt = f"{q} {op} 1'b1" if bug == "no_wrap" else f"last ? {w}'d{load} : {q} {op} 1'b1"
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    step = f"{q} <= {nxt};" if bug == "enable_ignored" else f"if ({en}) {q} <= {nxt};"
    regs, clr, upd = "", "", ""
    if p["tick"] == "wrapped":
        regs = "  reg t;\n"
        clr = " t <= 1'b0;"
        upd = f"      t <= {'last' if bug == 'tick_ignores_en' else f'{en} && last'};\n"
        drive = "t"
        if bug == "tick_late":
            regs += "  reg t_d;\n"
            clr += " t_d <= 1'b0;"
            upd += "      t_d <= t;\n"
            drive = "t_d"
    else:
        ref_term = _consts(m, p["dir"])[1]
        drive = "last"
        if bug == "tick_late":
            drive = f"({q} == {w}'d{_consts(m, p['dir'])[2]})"
        if bug == "tick_early":
            drive = f"({q} == {w}'d{ref_term - 1 if p['dir'] == 'up' else ref_term + 1})"
    gate, gate_end = (f"if ({en}) begin ", " end") if bug == "reset_needs_en" else ("", "")
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {en},\n    output reg [{w - 1}:0] {q},\n"
        f"    output {tick}\n);\n{regs}  wire last = ({q} == {w}'d{term});\n"
        f"  always @(posedge clk) begin\n    if ({active}) begin {gate}{q} <= {w}'d{start};{clr}{gate_end} end\n"
        f"    else begin\n{upd}      {step}\n    end\n  end\n  assign {tick} = {drive};\nendmodule\n"
    )


def bugs(p):
    return [
        "early_wrap",
        "no_wrap" if p["m"] & (p["m"] - 1) else "reset_needs_en",  # a power-of-two M wraps by itself
        "enable_ignored",
        "reset_value",
        "reset_polarity",
        "dir_flip",
        "tick_late",
        "tick_ignores_en" if p["tick"] == "wrapped" else "tick_early",
    ]


PHRASES = (
    "Behaviour: a modulo-{m} {dir} counter on the rising edge of `clk`. {rst_s} Otherwise, on an edge where `{en}` is "
    "1, {count_s}; when `{en}` is 0 the count holds. {tick_s}\n\nExample: {ex}",
    "Implement a counter that cycles through the {m} values 0..{top} {order}. `{q}` is the registered count. {rst_s} "
    "The count advances by one step on each rising edge of `clk` where `{en}` is 1 ({count_s}) and keeps its value "
    "otherwise. {tick_s}\n\nWorked example: {ex}",
    "Sequential circuit, rising edge of `clk`, synchronous controls only. `{q}` counts {dir} modulo {m}: {count_s}, "
    "but only on edges where `{en}` is 1. {rst_s} {tick_s}\n\n{ex}",
)


def _plan(p, rng, cycles):
    term = _consts(p["m"], p["dir"])[1]
    plan, state = [], (0, 0)
    en = 1
    while len(plan) < cycles:
        if len(plan) < 2 or rng.random() < min(0.02, 0.25 / p["m"]):  # rare enough that big counts wrap
            c = (1, int(rng.random() < 0.4))  # resets with the enable low too: a reset must not need it
        else:
            if rng.random() < 0.12:
                en = int(rng.random() < 0.75)
            e = en if rng.random() < 0.95 else 1 - en
            # Often hold the enable low while the count sits at its terminal value: a wrap must need the enable.
            if state[0] == term and rng.random() < 0.5:
                e = 0
            c = (0, e)
        plan.append(c)
        state = _step(p, state, *c)
    return plan


def build(p, surface, stimulus, module_name):
    m, up = p["m"], p["dir"] == "up"
    w = (m - 1).bit_length()
    ports = list(
        surface.choice(
            [
                ("rst", "en", "count", "wrap"),
                ("reset", "enable", "value", "tick"),
                ("clr", "ce", "q", "tc"),
                ("srst", "step", "cnt", "done"),
            ]
        )
    )
    if p["reset_low"]:
        ports[0] += "_n"
    rst, en, q, tick = ports
    module = module_name(surface, identity(NAME, p))
    start, term, load = _consts(m, p["dir"])
    lvl = "low" if p["reset_low"] else "high"
    rst_s = (
        f"`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active, `{q}` becomes {start}"
        + (" and `{t}` becomes 0." if p["tick"] == "wrapped" else ".").format(t=tick)
    )
    if up:
        count_s = f"`{q}` increments by 1, and from {m - 1} it wraps to 0"
    else:
        count_s = f"`{q}` decrements by 1, and from 0 it wraps to {m - 1}"
    if p["tick"] == "wrapped":
        tick_s = (
            f"`{tick}` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made "
            f"the counter wrap (`{en}` was 1 and the count went from {term} to {load}), and to 0 otherwise, so it is 1 "
            f"for exactly the clock cycle that follows the wrapping edge."
        )
    else:
        tick_s = (
            f"`{tick}` is the terminal-count flag, a function of the current count only: it is 1 exactly while "
            f"`{q}` equals {term} (whatever `{en}` is), and 0 otherwise."
        )
    trace = golden_run(p, [(1, 1)] + [(0, 1)] * (m + 1))
    tail = trace[-4:]
    first = len(trace) - 4
    ex = (
        f"After a reset edge `{q}` = {trace[0][0]} and `{tick}` = {trace[0][1]}. Holding `{en}` at 1, the edges that "
        f"follow give ({q}, {tick}) = "
        + ", ".join(f"({c}, {t})" for c, t in trace[1:4])
        + f", ..., and edges {first} to {first + 3} after the reset give "
        + ", ".join(f"({c}, {t})" for c, t in tail)
        + "."
    )
    ins = [(rst, 1), (en, 1)]
    outs = [(q, w), (tick, 1)]
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", ins, outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            m=m,
            top=m - 1,
            dir=p["dir"],
            order="in increasing order" if up else "in decreasing order",
            q=q,
            en=en,
            rst_s=rst_s,
            count_s=count_s,
            tick_s=tick_s,
            ex=ex,
        )
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    on = 0 if p["reset_low"] else 1

    def cycles(k):
        plan = _plan(p, stimulus, k)
        return [
            ({rst: on if r else 1 - on, en: e}, {q: c, tick: t})
            for (r, e), (c, t) in zip(plan, golden_run(p, plan), strict=True)
        ]

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(ins[0][0], on, "sync"),
        module=module,
        inputs=ins,
        outputs=outs,
        vectors=cycles(360),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=cycles(3000),
        moore=True,
    )
