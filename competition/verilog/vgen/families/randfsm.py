"""Moore FSM from a random state table: 3-6 states, 1-2 input bits, 1-3 output bits, synchronous reset to S0.

Every drawn machine has all states reachable from S0 and no two equivalent states, so a changed table entry is a
real behaviour change. Held out: never generated for training.
"""

from vgen.items import BuildRefused, Item, identity, spec_ports
from vgen.machines import canonical_signature, hand_train_signatures, shared_output_bit

NAME = "randfsm"
HELDOUT = True
# The random walk steers towards transitions taken fewer than COVER times; a target, not a promise (a short walk over
# many transitions takes some once). The bench then grows until every single-destination change of the table that
# alters behaviour fails a check, so every transition whose destination matters is taken at least once.
COVER = 3
# Random tables drawn before giving up on a reachable, minimal one; the worst shape (6 states, 1 input bit, 1 output
# bit) needs about 4 on average and 24 at most over 300 draws.
MAX_REDRAWS = 1000


def _reachable(nxt):
    seen, todo = {0}, [0]
    while todo:
        for t in nxt[todo.pop()]:
            if t not in seen:
                seen.add(t)
                todo.append(t)
    return len(seen) == len(nxt)


def _minimal(nxt, out):
    """True if no two states are equivalent (Moore partition refinement)."""
    cls = list(out)
    while True:
        sig = [(cls[s], tuple(cls[t] for t in nxt[s])) for s in range(len(nxt))]
        ids = {}
        new = [ids.setdefault(g, len(ids)) for g in sig]
        if len(ids) == len(set(cls)):
            return len(ids) == len(nxt)
        cls = new


def draw(rng, region):
    s, nin, nout = rng.choice(range(3, 7)), rng.choice([1, 2]), rng.choice([1, 2, 3])
    for _ in range(MAX_REDRAWS):
        nxt = [[rng.randrange(s) for _ in range(1 << nin)] for _ in range(s)]
        out = [rng.randrange(1 << nout) for _ in range(s)]
        if _reachable(nxt) and _minimal(nxt, out):
            break
    else:
        raise ValueError(f"no reachable, minimal {s}-state table in {MAX_REDRAWS} draws")
    return {"states": s, "nin": nin, "nout": nout, "next": nxt, "out": out, "reset_low": rng.choice([False, True])}


def _is_int(v, values) -> bool:
    return type(v) is int and v in values


def validate(p, region):
    """Raise ValueError unless ``p`` is a table draw() can return: the exact fields and types, every table entry in
    range, every state reachable and no two equivalent."""
    if set(p) != {"states", "nin", "nout", "next", "out", "reset_low"} or type(p["reset_low"]) is not bool:
        raise ValueError(f"randfsm: fields {sorted(p)} or reset_low {p.get('reset_low')!r} differ from a draw")
    s, nin, nout = p["states"], p["nin"], p["nout"]
    if not (_is_int(s, range(3, 7)) and _is_int(nin, (1, 2)) and _is_int(nout, (1, 2, 3))):
        raise ValueError(f"randfsm: states {s!r}, nin {nin!r} or nout {nout!r} outside 3..6, 1..2, 1..3")
    nxt, out = p["next"], p["out"]
    if not (type(nxt) is list and len(nxt) == s and all(type(r) is list and len(r) == 1 << nin for r in nxt)
            and all(_is_int(v, range(s)) for r in nxt for v in r)):
        raise ValueError(f"randfsm: next is not a {s} x {1 << nin} table of states")
    if not (type(out) is list and len(out) == s and all(_is_int(v, range(1 << nout)) for v in out)):
        raise ValueError(f"randfsm: out is not {s} words of {nout} bits")
    if not (_reachable(nxt) and _minimal(nxt, out)):
        raise ValueError("randfsm: table has an unreachable state or two equivalent states")


def refusal(p):
    """A table whose minimal machine is that of a sequential hand-train task (outputs packed, bit and input order and
    reset polarity aside), or any of whose output bits, itself or inverted, is an output bit of one, is refused:
    training already holds that circuit or that output."""
    task = hand_train_signatures().get(canonical_signature(p["nin"], p["next"], p["out"]))
    if task:
        return f"randfsm: the machine equals hand-train task {task}"
    task = shared_output_bit(p["nin"], p["next"], p["out"])
    return f"randfsm: an output bit equals one of hand-train task {task}" if task else None


def golden_run(p, plan):
    """plan: [(reset_active, input)] -> [output] after each clock edge."""
    st, res = 0, []
    for reset, a in plan:
        st = 0 if reset else p["next"][st][a]
        res.append(p["out"][st])
    return res


class BenchTooLong(BuildRefused):
    """The distinguishing words appended to a walk passed the caller's limit, so the bench cannot fit."""


def substitutions(p):
    """Every single-destination change of the table, one at a time: (state, input, new destination)."""
    s, na = p["states"], 1 << p["nin"]
    for q in range(s):
        for a in range(na):
            for t in range(s):
                if t != p["next"][q][a]:
                    yield q, a, t


def survives(p, plan, want, q, a, t):
    """True if the table with entry (q, a) sent to t gives the outputs ``want`` on every step of ``plan``
    ([(reset_active, input)]); the replay stops at the first step whose output differs."""
    nxt, out, st = p["next"], p["out"], 0
    for (reset, b), w in zip(plan, want, strict=True):
        if reset:
            st = 0
        elif st == q and b == a:
            st = t
        else:
            st = nxt[st][b]
        if out[st] != w:
            return False
    return True


def substituted(p, q, a, t):
    nxt = [row[:] for row in p["next"]]
    nxt[q][a] = t
    return {**p, "next": nxt}


def distinguishing_word(p, other):
    """The shortest input word that, applied from S0 just after reset, makes the outputs of machines ``p`` and
    ``other`` (same state count and outputs) differ after its last edge; None if they are equivalent."""
    na = 1 << p["nin"]
    start = (0, 0)
    back, frontier = {start: None}, [start]
    while frontier:
        nxt_frontier = []
        for pair in frontier:
            for a in range(na):
                new = (p["next"][pair[0]][a], other["next"][pair[1]][a])
                if new in back:
                    continue
                back[new] = (pair, a)
                if p["out"][new[0]] != other["out"][new[1]]:
                    word, at = [], new
                    while back[at] is not None:
                        at, b = back[at]
                        word.append(b)
                    return word[::-1]
                nxt_frontier.append(new)
        frontier = nxt_frontier
    return None


def surviving_substitutions(p, plan):
    """Substitutions that change behaviour but whose outputs on ``plan`` ([(reset_active, input)]) all match."""
    want = golden_run(p, plan)
    return [
        (q, a, t)
        for q, a, t in substitutions(p)
        if survives(p, plan, want, q, a, t) and distinguishing_word(p, substituted(p, q, a, t)) is not None
    ]


def _replay_plan(vectors, rst, x, reset_on):
    return [(int(ins[rst] == reset_on), ins[x]) for ins, _ in vectors]


def _live(p):
    """Behaviour-changing substitutions, one at a time."""
    return (s for s in substitutions(p) if distinguishing_word(p, substituted(p, *s)) is not None)


def sample_live(p, k):
    """A fixed, spread-out sample of ``k`` behaviour-changing substitutions (all of them when there are fewer): every
    step-th one in table order, step = (their count) // k. Two passes over the substitutions, nothing stored."""
    step = max(1, sum(1 for _ in _live(p)) // k)
    return [s for i, s in enumerate(_live(p)) if i % step == 0][:k]


def _stay_entry(p):
    """The first transition (in state, input order from S1) that leaves its state."""
    for q in list(range(1, p["states"])) + [0]:
        for a, t in enumerate(p["next"][q]):
            if t != q:
                return q, a
    raise ValueError("a reachable machine with more than one state has a transition that leaves its state")


def rtl(p, module, ports, bug=None):
    rst, x, y = ports
    s, nin, nout = p["states"], p["nin"], p["nout"]
    sw = (s - 1).bit_length()
    nxt = [row[:] for row in p["next"]]
    out = p["out"][:]
    if bug == "next_last":
        nxt[s - 1][-1] = (nxt[s - 1][-1] + 1) % s
    elif bug == "next_first":
        nxt[0][0] = (nxt[0][0] + 1) % s
    elif bug == "stay":
        q, a = _stay_entry(p)
        nxt[q][a] = q
    elif bug == "out_flip":
        out[s - 1] ^= 1
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    reset_to = 1 if bug == "reset_state" else 0
    sel = x
    if bug == "input_swap":
        sel = f"{{{x}[0], {x}[1]}}" if nin == 2 else f"!{x}"
    arms = []
    for q in range(s):
        inner = " ".join(f"{nin}'d{a}: st <= {sw}'d{t};" for a, t in enumerate(nxt[q]))
        arms.append(f"        {sw}'d{q}: case ({sel}) {inner} endcase")
    outs = "\n".join(f"      {sw}'d{q}: o = {nout}'d{v};" for q, v in enumerate(out))
    late = bug == "late_output"
    lines = [
        f"  reg [{sw - 1}:0] st;",
        f"  reg [{nout - 1}:0] o;",
        "  always @(posedge clk) begin",
        f"    if ({active}) st <= {sw}'d{reset_to};",
        "    else\n      case (st)",
        *arms,
        f"        default: st <= {sw}'d0;",
        "      endcase",
        "  end",
        "  always @* begin",
        "    case (st)",
        outs,
        f"      default: o = {nout}'d0;",
        "    endcase",
        "  end",
    ]
    if late:
        # The output is registered from the state before the edge instead of decoded from the current state.
        lines += [f"  reg [{nout - 1}:0] o_q;", "  always @(posedge clk) o_q <= o;", f"  assign {y} = o_q;"]
    else:
        lines.append(f"  assign {y} = o;")
    xw = f"[{nin - 1}:0] " if nin > 1 else ""
    yw = f"[{nout - 1}:0] " if nout > 1 else ""
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {xw}{x},\n    output {yw}{y}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


BUGS = ("next_last", "next_first", "stay", "out_flip", "reset_state", "reset_polarity", "input_swap", "late_output")


def _val(v, w):
    return f"{w}'b{v:0{w}b}" if w > 1 else str(v)


def _table(p, x, y):
    nin, nout = p["nin"], p["nout"]
    head = f"| state | `{y}` | " + " | ".join(f"next if `{x}` = {_val(a, nin)}" for a in range(1 << nin)) + " |"
    rule = "|" + "---|" * (2 + (1 << nin))
    rows = [
        f"| S{q} | {_val(p['out'][q], nout)} | " + " | ".join(f"S{t}" for t in p["next"][q]) + " |"
        for q in range(p["states"])
    ]
    return "\n".join([head, rule, *rows])


PHRASES = (
    "Behaviour: a Moore state machine with {s} states S0..S{top}, clocked on the rising edge of `clk`. On every "
    "rising edge the machine moves to the next state given by the table below for its current state and the value of "
    "`{x}` sampled on that edge. The output `{y}` depends only on the current state (column `{y}`). `{rst}` is a "
    "synchronous reset, active {lvl}: on a rising edge where it is active the machine goes to S0 regardless of `{x}`. "
    "The state encoding is up to you.",
    "Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone "
    "determines `{y}`; the next state is looked up from the current state and `{x}`. Reset `{rst}` is synchronous "
    "and active {lvl}, and puts the machine in S0. Choose any state encoding.",
    "Sequential circuit, rising edge of `clk`. It has {s} states; after each edge it is in the state the table gives "
    "for (state before the edge, `{x}` at the edge), and `{y}` always shows the output listed for the state it is in "
    "now (no dependence on `{x}`). `{rst}` (synchronous, active {lvl}) sends it to S0 at the next edge.",
)


def _plan(p, rng, cycles, reset_on, limit=None):
    s, na = p["states"], 1 << p["nin"]
    nxt = p["next"]
    cov = {(q, a): 0 for q in range(s) for a in range(na)}
    plan, st = [(1, rng.randrange(na)), (1, rng.randrange(na))], 0
    while len(plan) < cycles:
        if rng.random() < 0.03:
            plan.append((1, rng.randrange(na)))
            st = 0
            continue
        todo = [a for a in range(na) if cov[(st, a)] < COVER]
        if todo and rng.random() < 0.8:
            a = rng.choice(todo)
        elif rng.random() < 0.7 and any(c < COVER for c in cov.values()):
            # Breadth-first towards the nearest state with a transition still to cover; take its first step.
            first, frontier, seen, a = {}, [st], {st}, None
            while frontier and a is None:
                nxt_frontier = []
                for q in frontier:
                    if q != st and any(cov[(q, b)] < COVER for b in range(na)):
                        a = first[q]
                        break
                    for b in range(na):
                        t = nxt[q][b]
                        if t not in seen:
                            seen.add(t)
                            first[t] = first.get(q, b)
                            nxt_frontier.append(t)
                frontier = nxt_frontier
            if a is None:
                a = rng.randrange(na)
        else:
            a = rng.randrange(na)
        cov[(st, a)] += 1
        plan.append((0, a))
        st = nxt[st][a]
    plan = plan[:cycles]
    # Visiting an edge does not show where it leads. For every changed destination that the random walk cannot tell
    # apart, append a reset and the shortest word that exposes it, so every such substitution fails a check. With a
    # ``limit``, raise BenchTooLong as soon as the plan passes it instead of building the rest.
    want = golden_run(p, plan)
    for q, a, t in substitutions(p):
        if survives(p, plan, want, q, a, t):
            word = distinguishing_word(p, substituted(p, q, a, t))
            if word is not None:
                plan += [(1, rng.randrange(na))] + [(0, b) for b in word]
                if limit is not None and len(plan) > limit:
                    raise BenchTooLong(f"distinguishing words took the bench past {limit} cycles")
                want = golden_run(p, plan)
    return [(reset, a, reset_on if reset else 1 - reset_on) for reset, a in plan]


def build(p, surface, stimulus, module_name):
    ports = surface.choice([("rst", "x", "y"), ("reset", "ctl", "flags"), ("clr", "sel", "z"), ("rst", "a", "q")])
    rst, x, y = ports
    if p["reset_low"]:
        rst = rst + "_n"
        ports = (rst, x, y)
    module = module_name(surface, identity(NAME, p))
    nin, nout, na = p["nin"], p["nout"], 1 << p["nin"]
    ex_in = [stimulus.randrange(na) for _ in range(6)]
    ex_out = golden_run(p, [(0, a) for a in ex_in])
    example = (
        f"Example: starting in S0 (just after reset), `{x}` = "
        + ", ".join(_val(a, nin) for a in ex_in)
        + f" on six successive rising edges gives `{y}` = "
        + ", ".join(_val(v, nout) for v in ex_out)
        + " after those edges."
    )
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", [(rst, 1), (x, nin)], [(y, nout)])
        + "\n\n"
        + surface.choice(PHRASES).format(
            s=p["states"], top=p["states"] - 1, x=x, y=y, rst=rst, lvl="low" if p["reset_low"] else "high"
        )
        + "\n\n"
        + _table(p, x, y)
        + "\n\n"
        + example
        + "\n"
    )
    reset_on = 0 if p["reset_low"] else 1

    def cycles(n):
        plan = _plan(p, stimulus, n, reset_on)
        res = golden_run(p, [(reset, a) for reset, a, _ in plan])
        return [({rst: level, x: a}, {y: v}) for (_, a, level), v in zip(plan, res, strict=True)]

    vectors = cycles(360)
    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(rst, reset_on, "sync"),
        module=module,
        inputs=[(rst, 1), (x, nin)],
        outputs=[(y, nout)],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in BUGS},
        # Every single-destination change of the table that alters behaviour must fail the bench. All of them are
        # replayed against the bench's vectors in Python (exact: the bench's expected values come from the same
        # model); a fixed sample of them also runs in Icarus, so the replay is checked against the simulator.
        required={
            f"fsm_edge:S{q}/{a}->S{t}": rtl(substituted(p, q, a, t), module, ports)
            for q, a, t in sample_live(p, 6)
        },
        replay_survivors=[f"S{q}/{a}->S{t}" for q, a, t in surviving_substitutions(p, _replay_plan(vectors, rst, x, reset_on))],
        big_vectors=cycles(3000),
        moore=True,
    )
