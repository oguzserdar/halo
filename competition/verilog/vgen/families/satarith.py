"""Saturating N-bit add or subtract, unsigned or two's complement, with an optional saturation flag."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "satarith"
HELDOUT = False
REGIONS = {"train": [*range(4, 9), *range(15, 25)], "eval": range(9, 15)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(4, 25))
EXHAUSTIVE_MAX = 5  # both operands exhaustive up to 2 x 5 input bits (1,024 checks)


def refusal(p):
    """The 8-bit unsigned saturating subtractor's flag is a < b, the hand-held-out abs_diff8 less-than output; that
    function is never trained on."""
    if p["n"] == 8 and p["op"] == "sub" and not p["signed"] and p["flag"]:
        return "satarith: 8-bit unsigned subtract with its flag refused: the flag is the 8-bit unsigned less-than"
    return None


def draw(rng, region):
    return {
        "n": rng.choice(REGIONS[region]),
        "op": rng.choice(["add", "sub"]),
        "signed": rng.choice([False, True]),
        "flag": rng.choice([False, True]),
    }


def _limits(n, signed):
    return (-(1 << (n - 1)), (1 << (n - 1)) - 1) if signed else (0, mask(n))


def golden(p, a, b):
    n = p["n"]
    lo, hi = _limits(n, p["signed"])
    if p["signed"]:
        a, b = (a - (1 << n) if a >> (n - 1) else a), (b - (1 << n) if b >> (n - 1) else b)
    exact = a + b if p["op"] == "add" else a - b
    y = min(hi, max(lo, exact))
    return y & mask(n), int(y != exact)


def rtl(p, module, ports, bug=None):
    n, signed, op = p["n"], p["signed"] != (bug == "signedness"), p["op"]
    a, b, y, s = ports
    if bug == "op_flip":
        op = "sub" if op == "add" else "add"
    x, z = (b, a) if bug == "swap" else (a, b)
    sym = "+" if op == "add" else "-"
    if signed:
        ext = f"wire [{n}:0] r = {{{x}[{n - 1}], {x}}} {sym} {{{z}[{n - 1}], {z}}};"
        over = "r[0]" if bug == "wrong_bit" else f"(r[{n}] ^ r[{n - 1}])"
        top, bot = f"{{1'b0, {{{n - 1}{{1'b1}}}}}}", f"{{1'b1, {{{n - 1}{{1'b0}}}}}}"
        if bug == "off_by_one":
            top = f"{{1'b0, {{{n - 2}{{1'b1}}}}, 1'b0}}"
        clamp = f"(r[{n}] ? {top} : {bot})" if bug == "clamp_swap" else f"(r[{n}] ? {bot} : {top})"
    else:
        ext = f"wire [{n}:0] r = {{1'b0, {x}}} {sym} {{1'b0, {z}}};"
        over = f"r[{n - 1}]" if bug == "wrong_bit" else f"r[{n}]"
        full = f"{{{n}{{1'b1}}}}" if op == "add" else f"{n}'d0"
        if bug == "off_by_one":
            full = f"{{{{{n - 1}{{1'b1}}}}, 1'b0}}" if op == "add" else f"{n}'d1"
        if bug == "clamp_swap":
            full = f"{n}'d0" if op == "add" else f"{{{n}{{1'b1}}}}"
        clamp = full
    over_used = "1'b0" if bug == "wrap" else over
    lines = [f"  {ext}", f"  wire ov = {over_used};", f"  assign {y} = ov ? {clamp} : r[{n - 1}:0];"]
    if p["flag"]:
        lines.append(f"  assign {s} = {'~' if bug == 'flag_invert' else ''}ov;")
    outs = f",\n    output {s}" if p["flag"] else ""
    return (
        f"module {module} (\n    input [{n - 1}:0] {a},\n    input [{n - 1}:0] {b},\n"
        f"    output [{n - 1}:0] {y}{outs}\n);\n" + "\n".join(lines) + "\nendmodule\n"
    )


def bugs(p):
    out = ["wrap", "op_flip", "signedness", "wrong_bit", "off_by_one", "clamp_swap"]
    if p["op"] == "sub":
        out.append("swap")
    if p["flag"]:
        out.append("flag_invert")
    return out


PHRASES = (
    "Behaviour (purely combinational): `{y}` = `{a}` {sym} `{b}`, where both operands and the result are {kind}. "
    "When the exact result does not fit in {n} bits, `{y}` takes the nearest representable value ({lo} or {hi}) "
    "instead of wrapping around.{flag} Example: {a} = {ea}, {b} = {eb} gives {y} = {ey}.",
    "Compute `{a}` {sym} `{b}` on {n}-bit {kind} numbers with saturation: a result above {hi} is clamped to {hi} and "
    "a result below {lo} is clamped to {lo}; otherwise it is exact.{flag} No clock. For example, {a} = {ea} and "
    "{b} = {eb} produce {y} = {ey}.",
    "A combinational {kind} {word} with clamping. Interpret `{a}` and `{b}` as {kind} {n}-bit values and drive `{y}` "
    "with {a} {sym} {b}, limited to the range {lo}..{hi} (values outside the range become the closest end of it)."
    "{flag} Worked example: {ea} {sym} {eb} -> {ey}.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    ports = surface.choice([("a", "b", "y", "sat"), ("x", "z", "result", "clipped"), ("lhs", "rhs", "out", "ovf")])
    a, b, y, s = ports
    module = module_name(surface, identity(NAME, p))
    lo, hi = _limits(n, p["signed"])

    def show(v):
        return v - (1 << n) if p["signed"] and v >> (n - 1) else v

    # Raw n-bit operand patterns for the worked example, chosen so that it shows a clamp.
    if p["op"] == "add":
        ea, eb = ((1 << (n - 1)) - 2, 5) if p["signed"] else (mask(n) - 1, 3)
    else:
        ea, eb = ((1 << (n - 1)) + 1, 5) if p["signed"] else (3, 7)
    ey = golden(p, ea & mask(n), eb & mask(n))[0]
    flag = f" `{s}` is 1 exactly when the result was clamped, else 0." if p["flag"] else ""
    outs = [(y, n)] + ([(s, 1)] if p["flag"] else [])
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(a, n), (b, n)], outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            a=a,
            b=b,
            y=y,
            n=n,
            sym="+" if p["op"] == "add" else "-",
            lo=lo,
            hi=hi,
            flag=flag,
            kind="two's-complement signed" if p["signed"] else "unsigned",
            word="adder" if p["op"] == "add" else "subtractor",
            ea=show(ea & mask(n)),
            eb=show(eb & mask(n)),
            ey=show(ey),
        )
        + "\n"
    )

    def vec(av, bv):
        yv, sv = golden(p, av, bv)
        return ({a: av, b: bv}, {y: yv, **({s: sv} if p["flag"] else {})})

    special = [0, 1, mask(n), 1 << (n - 1), (1 << (n - 1)) - 1, (1 << (n - 1)) + 1, mask(n) - 1]
    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(av, bv) for av in range(1 << n) for bv in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        vectors = [vec(av, bv) for av in special for bv in special]
        vectors += [vec(stimulus.getrandbits(n), stimulus.getrandbits(n)) for _ in range(700)]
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
