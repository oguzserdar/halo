"""Absolute difference |a - b| of two N-bit operands, unsigned or two's complement.

Held out: never generated for training. Draws never set the a-below-b flag: that output is the less-than of the
training family compare. The flag code stays only to rebuild retired items, and --from-manifest refuses it.
"""

from vgen.items import Item, identity, mask, spec_ports

NAME = "absdiff"
HELDOUT = True
WIDTHS = range(3, 13)
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", WIDTHS)
EXHAUSTIVE_MAX = 5  # both operands exhaustive up to 2 x 5 input bits (1,024 checks)


def draw(rng, region):
    # "flag" stays in the parameters, always False, so the identities of earlier flagless items do not change.
    return {"n": rng.choice(WIDTHS), "signed": rng.choice([False, True]), "flag": False}


def _value(p, v):
    n = p["n"]
    return v - (1 << n) if p["signed"] and v >> (n - 1) else v


def golden(p, a, b):
    """The magnitude always fits N unsigned bits: at most 2^N - 1 in both interpretations."""
    va, vb = _value(p, a), _value(p, b)
    return abs(va - vb), int(va < vb)


def rtl(p, module, ports, bug=None):
    n = p["n"]
    a, b, y, lt = ports
    signed = p["signed"] != (bug == "signedness")
    ea, eb = (f"{a}[{n - 1}]", f"{b}[{n - 1}]") if signed else ("1'b0", "1'b0")
    neg = f"d[{n - 1}]" if bug == "wrong_sign_bit" else f"d[{n}]"
    if bug == "no_abs":
        mag = "d"
    elif bug == "clamp_zero":
        mag = f"{neg} ? {n + 1}'d0 : d"
    elif bug == "ones_complement":
        mag = f"{neg} ? ~d : d"
    else:
        mag = f"{neg} ? (bx - ax) : d"
    out = f"{{1'b0, m[{n - 2}:0]}}" if bug == "drop_msb" else f"m[{n - 1}:0]"
    lines = [
        f"  wire [{n}:0] ax = {{{ea}, {a}}};",
        f"  wire [{n}:0] bx = {{{eb}, {b}}};",
        f"  wire [{n}:0] d = ax - bx;",
        f"  wire [{n}:0] m = {mag};",
        f"  assign {y} = {out};",
    ]
    outs = f"    output [{n - 1}:0] {y}"
    if p["flag"]:
        less = f"d[{n}] | (d == {n + 1}'d0)" if bug == "flag_le" else f"d[{n}]"
        lines.append(f"  assign {lt} = {less};")
        outs += f",\n    output {lt}"
    return (
        f"module {module} (\n    input [{n - 1}:0] {a},\n    input [{n - 1}:0] {b},\n{outs}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


def bugs(p):
    out = ["signedness", "wrong_sign_bit", "no_abs", "clamp_zero", "ones_complement", "drop_msb"]
    if p["flag"]:
        out.append("flag_le")
    return out


PHRASES = (
    "Behaviour (purely combinational): interpret `{a}` and `{b}` as {kind} {n}-bit numbers ({lo}..{hi}) and drive "
    "`{y}` with the absolute value of their difference, |{a} - {b}|, as an unsigned number of {n} bits. The exact "
    "result always fits: it lies between 0 and {top}.{flag} Example: {a} = {ea}, {b} = {eb} gives {y} = {ey}.",
    "Compute the distance between two {kind} {n}-bit operands: `{y}` = |`{a}` - `{b}`|, computed exactly (no "
    "wrap-around) and output as an unsigned {n}-bit value in the range 0..{top}. The operands range over {lo}..{hi}."
    "{flag} No clock. For example, {a} = {ea} and {b} = {eb} produce {y} = {ey}.",
    "A combinational absolute-difference unit. `{a}` and `{b}` are {kind} ({lo} to {hi}). `{y}` is the larger "
    "operand minus the smaller one, as an unsigned number (0 to {top}){note}.{flag} Worked example: {a} = {ea}, {b} = {eb} -> {y} = {ey}.",
)


def build(p, surface, stimulus, module_name):
    n, signed = p["n"], p["signed"]
    ports = surface.choice([("a", "b", "y", "lt"), ("x", "z", "gap", "below"), ("lhs", "rhs", "diff", "less")])
    a, b, y, lt = ports
    module = module_name(surface, identity(NAME, p))
    lo, hi = (-(1 << (n - 1)), (1 << (n - 1)) - 1) if signed else (0, mask(n))
    # Worked example: operands of opposite sign when signed, so the magnitude exceeds the operand range.
    if signed:
        ea, eb = (stimulus.randrange(-(1 << (n - 1)), -1), stimulus.randrange(1, 1 << (n - 1)))
    else:
        ea, eb = stimulus.randrange(0, 1 << (n - 1)), stimulus.randrange(1 << (n - 1), 1 << n)
    ey = golden(p, ea & mask(n), eb & mask(n))[0]
    flag = (
        f" Also drive `{lt}` with 1 when `{a}` is strictly less than `{b}` (in the same {'signed' if signed else 'unsigned'} "
        "interpretation), and 0 otherwise."
        if p["flag"]
        else ""
    )
    outs = [(y, n)] + ([(lt, 1)] if p["flag"] else [])
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(a, n), (b, n)], outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            a=a,
            b=b,
            y=y,
            n=n,
            lo=lo,
            hi=hi,
            top=mask(n),
            note=f"; `{y}` itself is unsigned although the operands are signed" if signed else "",
            flag=flag,
            kind="two's-complement signed" if signed else "unsigned",
            ea=ea,
            eb=eb,
            ey=ey,
        )
        + "\n"
    )

    def vec(av, bv):
        yv, lv = golden(p, av, bv)
        return ({a: av, b: bv}, {y: yv, **({lt: lv} if p["flag"] else {})})

    special = [0, 1, 2, mask(n), mask(n) - 1, 1 << (n - 1), (1 << (n - 1)) - 1, (1 << (n - 1)) + 1]
    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(av, bv) for av in range(1 << n) for bv in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        vectors = [vec(av, bv) for av in special for bv in special]
        for _ in range(700):
            av = stimulus.getrandbits(n)
            # Some near-equal pairs so a == b and differences of 1 are covered.
            bv = (av + stimulus.randrange(-2, 3)) & mask(n) if stimulus.random() < 0.1 else stimulus.getrandbits(n)
            vectors.append(vec(av, bv))
        big = [vec(stimulus.getrandbits(n), stimulus.getrandbits(n)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(a, n), (b, n)],
        outputs=outs,
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={bug: rtl(p, module, ports, bug) for bug in bugs(p)},
        big_vectors=big,
    )
