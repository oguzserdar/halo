"""Shared machinery for the control-logic training families (traffic, vending, handshake).

Each family turns its parameters into an explicit Moore machine (next-state table over all input words, an output word
per state, reset to S0) plus a behavioural spec. The machine drives everything the checks need, through the same code
as randfsm: the golden model, a bench that takes every transition whose destination matters and appends a
distinguishing word for every table substitution it would otherwise miss, the planted bugs, and the required FSM-edge substitutions. The reference is the
table as RTL behind a wrapper with the family's named ports; the spec never shows the table.
"""

from vgen.families import randfsm
from vgen.items import MAX_CHECKS, STATE_OUTPUTS, BuildRefused, Item, identity, port_lines, spec_ports

MUTANTS = ("next_last", "next_first", "stay", "out_flip", "reset_state", "reset_polarity", "late_output")
# Budgets checked while the machine is enumerated, before any bench is built. A bench has to take every edge (state,
# input word) to see where it leads, so a machine with more edges than MAX_CHECKS cannot get a bench that fits; the
# largest legal machine (handshake depth 1, width 3, hold) has 16 states and 512 edges.
MAX_INPUT_BITS = 5
MAX_EDGES = MAX_CHECKS
# Single-destination substitutions (edges x (states - 1)) the bench construction replays; the largest legal machine
# (handshake depth 2, width 2, hold) has 8,832.
MAX_SUBSTITUTIONS = 10_000
# The 3,000-cycle screening bench may grow by at most this many cycles of appended distinguishing words.
BIG_EXTRA = 2 * MAX_CHECKS


def machine(states: list, step, output, inputs: int) -> dict:
    """Enumerate a machine from S0 = states[0]: ``step(state, word)`` gives the next state, ``output(state)`` the
    output word. Returns {"keys": [...], "next": [[...]], "out": [...]} over the reachable states only.

    Raises BuildRefused, before storing more, once the input words, the edges or the substitutions pass their budgets
    (MAX_INPUT_BITS, MAX_EDGES, MAX_SUBSTITUTIONS): such parameters cannot give a bench within MAX_CHECKS."""
    if not 0 < inputs <= MAX_INPUT_BITS:
        raise BuildRefused(f"machine with {inputs} input bits: outside 1..{MAX_INPUT_BITS}")
    na = 1 << inputs
    keys, index, todo = [states[0]], {states[0]: 0}, [states[0]]
    while todo:
        s = todo.pop()
        for a in range(na):
            t = step(s, a)
            if t not in index:
                if (len(keys) + 1) * na > MAX_EDGES:
                    raise BuildRefused(f"machine past {MAX_EDGES // na} reachable states ({MAX_EDGES} edges) from "
                                     f"{states[0]!r}: no bench within {MAX_CHECKS} checks can take every edge; refuse "
                                     "these parameters in the family's admissible()")
                index[t] = len(keys)
                keys.append(t)
                todo.append(t)
    n = len(keys)
    if n * na * (n - 1) > MAX_SUBSTITUTIONS:
        raise BuildRefused(f"machine with {n} states and {na} input words has {n * na * (n - 1)} substitutions, past "
                         f"{MAX_SUBSTITUTIONS}")
    nxt = [[index[step(s, a)] for a in range(na)] for s in keys]
    return {"keys": keys, "next": nxt, "out": [output(s) for s in keys]}


def minimal(fsm: dict) -> dict:
    """machine()'s result with equivalent states merged (Moore partition refinement), states renumbered in the order
    machine() found them, S0 first; each class keeps the key of its first state. A planted bug that moves an edge
    or the reset between two equivalent states changes nothing, so a family whose state carries detail the outputs
    may never show (a synchronizer bit while idle) merges them first."""
    nxt, out = fsm["next"], fsm["out"]
    cls = list(out)
    while True:
        ids = {}
        new = [ids.setdefault((cls[s], tuple(cls[t] for t in nxt[s])), len(ids)) for s in range(len(nxt))]
        if len(ids) == len(set(cls)):
            break
        cls = new
    first = {}
    for s, c in enumerate(cls):
        first.setdefault(c, s)
    order = sorted(first, key=first.get)
    index = {c: i for i, c in enumerate(order)}
    return {
        "keys": [fsm["keys"][first[c]] for c in order],
        "next": [[index[cls[t]] for t in nxt[first[c]]] for c in order],
        "out": [out[first[c]] for c in order],
    }


def pack(ports, values: dict) -> int:
    word = 0
    for name, w in ports:
        word = (word << w) | values[name]
    return word


def unpack(ports, word: int) -> dict:
    out = {}
    for name, w in reversed(ports):
        out[name] = word & ((1 << w) - 1)
        word >>= w
    return out


def table_rtl(fsm: dict, module: str, rst: str, ins, outs, reset_low: bool, bug=None) -> str:
    """The table as a core module (randfsm's RTL) behind a wrapper with the named ports."""
    core = f"{module}_tbl"
    body = randfsm.rtl(fsm, core, (rst, "x", "y"), bug)
    nin, nout = fsm["nin"], fsm["nout"]
    x = "{" + ", ".join(n for n, _ in ins) + "}"
    y = "{" + ", ".join(n for n, _ in outs) + "}"
    return (
        body
        + f"\nmodule {module} (\n{port_lines('seq', [(rst, 1)] + list(ins), outs)}\n);\n"
        + f"  wire [{nin - 1}:0] x_w = {x};\n  wire [{nout - 1}:0] y_w;\n"
        + f"  {core} u_tbl (.clk(clk), .{rst}({rst}), .x(x_w), .y(y_w));\n"
        + f"  assign {y} = y_w;\nendmodule\n"
    )


def fitting_bench(vecs, cycles):
    """The bench from ``vecs(walk cycles, limit)``, which raises randfsm.BenchTooLong once the bench passes ``limit``.

    The walk of ``cycles`` is kept whenever its bench fits MAX_CHECKS. Otherwise a walk of half and one of twice the
    length are tried, each stopped as soon as it cannot fit, and the shorter bench that fits is kept; BenchTooLong
    if none fits."""
    try:
        return vecs(cycles, MAX_CHECKS)
    except randfsm.BenchTooLong:
        pass
    fits = []
    for n in (max(60, cycles // 2), 2 * cycles):
        try:
            fits.append(vecs(n, MAX_CHECKS))
        except randfsm.BenchTooLong:
            continue
    if not fits:
        raise randfsm.BenchTooLong(f"no walk of {cycles // 2}, {cycles} or {2 * cycles} cycles gives a bench within "
                                   f"{MAX_CHECKS} checks")
    return min(fits, key=len)


def build_item(name, p, fsm_keys, surface, stimulus, module_name, rst_base, ins, outs, spec_body, cycles=360):
    """An Item for a control family. ``fsm_keys`` is machine()'s result; ``ins``/``outs`` the named ports (without
    the clock and reset), packed MSB-first into the table's input and output words."""
    reset_low = p["reset_low"]
    rst = rst_base + ("_n" if reset_low else "")
    nin, nout = sum(w for _, w in ins), sum(w for _, w in outs)
    fsm = {"states": len(fsm_keys["keys"]), "nin": nin, "nout": nout, "next": fsm_keys["next"],
           "out": fsm_keys["out"], "reset_low": reset_low}
    module = module_name(surface, identity(name, p))
    reset_on = 0 if reset_low else 1
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", [(rst, 1)] + list(ins), outs)
        + "\n\n"
        + spec_body(rst, "low" if reset_low else "high")
        + "\n\n" + STATE_OUTPUTS + "\n"
    )

    def vecs(n, limit):
        plan = randfsm._plan(fsm, stimulus, n, reset_on, limit)
        res = randfsm.golden_run(fsm, [(r, a) for r, a, _ in plan])
        return [({rst: level, **unpack(ins, a)}, unpack(outs, v)) for (_, a, level), v in zip(plan, res, strict=True)]

    vectors = fitting_bench(vecs, cycles)
    replay = [(int(i[rst] == reset_on), pack(ins, i)) for i, _ in vectors]
    return Item(
        family=name,
        params=p,
        kind="seq",
        reset=(rst, reset_on, "sync"),
        module=module,
        inputs=[(rst, 1)] + list(ins),
        outputs=list(outs),
        vectors=vectors,
        spec=spec,
        ref=table_rtl(fsm, module, rst, ins, outs, reset_low),
        mutants={b: table_rtl(fsm, module, rst, ins, outs, reset_low, b) for b in MUTANTS},
        big_vectors=vecs(3000, 3000 + BIG_EXTRA),
        required={
            f"fsm_edge:S{q}/{a}->S{t}": table_rtl(randfsm.substituted(fsm, q, a, t), module, rst, ins, outs, reset_low)
            for q, a, t in randfsm.sample_live(fsm, 6)
        },
        replay_survivors=[f"S{q}/{a}->S{t}" for q, a, t in randfsm.surviving_substitutions(fsm, replay)],
        moore=True,
    )

