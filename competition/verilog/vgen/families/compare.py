"""Magnitude comparator: a set of relation flags (eq, ne, lt, le, gt, ge) between two N-bit numbers."""

import itertools

from vgen.items import Item, identity, mask, spec_ports

NAME = "compare"
HELDOUT = False
REGIONS = {"train": range(3, 9), "eval": range(9, 15)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(3, 15))
EXHAUSTIVE_MAX = 5  # both operands exhaustive up to 2 x 5 input bits (1,024 checks)
FLAGS = ("eq", "ne", "lt", "le", "gt", "ge")
ORDERING = ("lt", "le", "gt", "ge")
# Every 2- and 3-flag set that holds at least one ordering flag (with eq/ne alone, operand order would not matter).
FLAG_SETS = [list(c) for k in (2, 3) for c in itertools.combinations(FLAGS, k) if set(c) & set(ORDERING)]
MEANING = {
    "eq": "{a} is equal to {b}",
    "ne": "{a} is not equal to {b}",
    "lt": "{a} is less than {b}",
    "le": "{a} is less than or equal to {b}",
    "gt": "{a} is greater than {b}",
    "ge": "{a} is greater than or equal to {b}",
}
NAMES = (
    {"eq": "eq", "ne": "ne", "lt": "lt", "le": "le", "gt": "gt", "ge": "ge"},
    {"eq": "is_eq", "ne": "is_ne", "lt": "is_lt", "le": "is_le", "gt": "is_gt", "ge": "is_ge"},
    {"eq": "equal", "ne": "differ", "lt": "less", "le": "less_eq", "gt": "greater", "ge": "greater_eq"},
    {"eq": "f_eq", "ne": "f_ne", "lt": "f_lt", "le": "f_le", "gt": "f_gt", "ge": "f_ge"},
)


def refusal(p):
    """Every flag set holds an ordering flag, which for 8-bit unsigned operands is a < b (in one operand order or
    the other, or inverted), the hand-held-out abs_diff8 less-than output; that function is never trained on."""
    if p["n"] == 8 and not p["signed"]:
        return "compare: 8-bit unsigned compare refused: its ordering flags are the 8-bit unsigned less-than"
    return None


def draw(rng, region):
    return {"n": rng.choice(REGIONS[region]), "signed": rng.choice([False, True]), "flags": rng.choice(FLAG_SETS)}


def golden(p, a, b):
    n = p["n"]
    if p["signed"]:
        a, b = (a - (1 << n) if a >> (n - 1) else a), (b - (1 << n) if b >> (n - 1) else b)
    rel = {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}
    return {f: int(rel[f]) for f in p["flags"]}


def rtl(p, module, a, b, outs, bug=None):
    """outs: flag -> port name."""
    n = p["n"]
    signed = p["signed"] != (bug == "signedness")
    x, z = (b, a) if bug == "swap" else (a, b)
    sx, sz = f"{x}[{n - 1}]", f"{z}[{n - 1}]"
    if bug == "lsb_ignore":
        x, z, m = f"{x}[{n - 1}:1]", f"{z}[{n - 1}:1]", n - 1
    else:
        m = n
    ext_x = f"{{{sx}, {x}}}" if signed else f"{{1'b0, {x}}}"
    ext_z = f"{{{sz}, {z}}}" if signed else f"{{1'b0, {z}}}"
    lt_bit = m - 1 if bug == "narrow_diff" else m
    same = f"({a}[{n - 2}:0] == {b}[{n - 2}:0])" if bug == "eq_partial" else f"({a} == {b})"
    lines = [
        f"  wire [{m}:0] w_diff = {ext_x} - {ext_z};",
        f"  wire w_lt = w_diff[{lt_bit}];",
        f"  wire w_eq = {same};",
    ]
    expr = {"eq": "w_eq", "ne": "!w_eq", "lt": "w_lt", "le": "w_lt | w_eq", "gt": "!(w_lt | w_eq)", "ge": "!w_lt"}
    if bug == "strictness":  # each ordering flag gets the a == b case wrong
        expr.update(lt="w_lt | w_eq", le="w_lt", gt="!w_lt", ge="!(w_lt | w_eq)")
    lines += [f"  assign {outs[f]} = {expr[f]};" for f in p["flags"]]
    decl = "".join(f",\n    output {outs[f]}" for f in p["flags"])
    return (
        f"module {module} (\n    input [{n - 1}:0] {a},\n    input [{n - 1}:0] {b}{decl}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


BUGS = ("signedness", "swap", "narrow_diff", "strictness", "eq_partial", "lsb_ignore")

PHRASES = (
    "Behaviour (purely combinational): compare `{a}` and `{b}` as {kind} {n}-bit numbers. {flags} "
    "Example: {a} = {n}'b{ea}, {b} = {n}'b{eb} ({va} and {vb}) gives {res}.",
    "Both inputs are {n}-bit {kind} values. There is no clock; each output is a single bit that is 1 when its "
    "relation holds and 0 otherwise. {flags} For instance, {a} = {n}'b{ea} ({va}) and {b} = {n}'b{eb} ({vb}) "
    "produce {res}.",
    "Combinational logic only. Interpret `{a}` and `{b}` as {kind} integers of {n} bits and drive the relation "
    "flags: {flags} Worked example: {a} = {n}'b{ea} = {va}, {b} = {n}'b{eb} = {vb} -> {res}.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    a, b = surface.choice([("a", "b"), ("x", "y"), ("lhs", "rhs"), ("p", "q")])
    names = surface.choice(NAMES)
    outs = {f: names[f] for f in p["flags"]}
    module = module_name(surface, identity(NAME, p))
    kind = "two's-complement signed" if p["signed"] else "unsigned"

    def show(v):
        return v - (1 << n) if p["signed"] and v >> (n - 1) else v

    # Opposite top bits, so the example separates a signed from an unsigned comparison.
    ea = stimulus.getrandbits(n) | (1 << (n - 1))
    eb = stimulus.getrandbits(n) & mask(n - 1)
    if stimulus.random() < 0.5:
        ea, eb = eb, ea
    res = ", ".join(f"{outs[f]} = {v}" for f, v in golden(p, ea, eb).items())
    flags = " ".join(f"`{outs[f]}` is 1 exactly when {MEANING[f].format(a=a, b=b)}." for f in p["flags"])
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(a, n), (b, n)], [(outs[f], 1) for f in p["flags"]])
        + "\n\n"
        + surface.choice(PHRASES).format(
            a=a,
            b=b,
            n=n,
            kind=kind,
            flags=flags,
            ea=f"{ea:0{n}b}",
            eb=f"{eb:0{n}b}",
            va=show(ea),
            vb=show(eb),
            res=res,
        )
        + "\n"
    )

    def vec(av, bv):
        return ({a: av, b: bv}, {outs[f]: v for f, v in golden(p, av, bv).items()})

    def rand():
        av, r = stimulus.getrandbits(n), stimulus.random()
        if r < 0.25:
            return av, av
        if r < 0.5:
            return av, av ^ (1 << stimulus.randrange(n))  # differ in one bit, often a low one
        if r < 0.6:
            return av, (av + stimulus.choice([1, -1])) & mask(n)
        return av, stimulus.getrandbits(n)

    special = [0, 1, mask(n), 1 << (n - 1), (1 << (n - 1)) - 1, (1 << (n - 1)) + 1, mask(n) - 1]
    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(av, bv) for av in range(1 << n) for bv in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        vectors = [vec(av, bv) for av in special for bv in special]
        vectors += [vec(*rand()) for _ in range(700)]
        big = [vec(*rand()) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(a, n), (b, n)],
        outputs=[(outs[f], 1) for f in p["flags"]],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, a, b, outs),
        mutants={bug: rtl(p, module, a, b, outs, bug) for bug in BUGS},
        big_vectors=big,
    )
