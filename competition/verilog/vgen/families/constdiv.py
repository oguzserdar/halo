"""Division of an N-bit word by a constant: quotient, remainder or both, unsigned or two's-complement signed.

Validation family: never generated for training and never in the official eval (operations.json, split val).
"""

from vgen.items import Item, identity, mask, spec_ports

NAME = "constdiv"
HELDOUT = True  # never generated for training
WIDTHS = range(6, 15)
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", WIDTHS)
DIVISORS = (3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15)  # no power of two: those are a plain shift
EXHAUSTIVE_MAX = 10


def draw(rng, region):
    return {
        "n": rng.choice(WIDTHS),
        "k": rng.choice(DIVISORS),
        "out": rng.choice(["quotient", "remainder", "both"]),
        "signed": rng.choice([False, True]),
    }


def out_widths(p):
    """(quotient width, remainder width) wide enough for every result, two's complement when signed."""
    n, k = p["n"], p["k"]
    if p["signed"]:
        return ((1 << (n - 1)) // k).bit_length() + 1, (k - 1).bit_length() + 1
    return (mask(n) // k).bit_length(), (k - 1).bit_length()


def value(p, x):
    """The input word as a number: two's complement when signed."""
    n = p["n"]
    return x - (1 << n) if p["signed"] and x >> (n - 1) else x


def golden(p, x):
    """(quotient, remainder) as output words; the quotient rounds toward zero and x = q * k + r."""
    v, k = value(p, x), p["k"]
    q = abs(v) // k * (-1 if v < 0 else 1)
    r = v - q * k
    qw, rw = out_widths(p)
    return q & mask(qw), r & mask(rw)


def rtl(p, module, ports, bug=None):
    n, k, signed = p["n"], p["k"], p["signed"]
    x, q, r = ports
    qw, rw = out_widths(p)
    signed = signed != (bug == "signedness")
    src = x
    if bug == "drop_lsb_in":
        src = f"({x} & ~{n}'d1)"
    elif bug == "drop_msb_in":
        src = f"{{1'b0, {x}[{n - 2}:0]}}"
    kk = {"divisor_low": k - 1, "divisor_high": k + 1}.get(bug, k)
    xs, ks = (f"$signed({src})", f"{n}'sd{kk}") if signed else (src, f"{n}'d{kk}")
    shift = kk.bit_length() - 1
    if bug == "pow2":
        qe, re_ = (f"({xs} >>> {shift})" if signed else f"({xs} >> {shift})"), f"({src} & {n}'d{mask(shift)})"
    elif bug == "round_up":
        qe, re_ = f"(({xs} + {ks} - 1) / {ks})", f"(({ks} - {xs} % {ks}) % {ks})"
    else:
        qe, re_ = f"({xs} / {ks})", f"({xs} % {ks})"
    outs, lines = [], []
    first = True
    for want, port, w, expr in (("quotient", q, qw, qe), ("remainder", r, rw, re_)):
        if p["out"] not in (want, "both"):
            continue
        outs.append(f"    output [{w - 1}:0] {port}")
        if bug == "drop_top" and first:
            lines.append(f"  wire [{w - 1}:0] {port}_full = {expr};")
            lines.append(f"  assign {port} = {{1'b0, {port}_full[{w - 2}:0]}};")
        else:
            lines.append(f"  assign {port} = {expr};")
        first = False
    return (
        f"module {module} (\n    input [{n - 1}:0] {x},\n" + ",\n".join(outs) + "\n);\n" + "\n".join(lines)
        + "\nendmodule\n"
    )


def bugs(p):
    out = ["divisor_low", "divisor_high", "pow2", "round_up", "drop_lsb_in", "drop_msb_in", "drop_top"]
    return out + (["signedness"] if p["signed"] else [])


WHAT = {
    "quotient": "`{q}` is the quotient of `{x}` divided by {k}",
    "remainder": "`{r}` is the remainder of `{x}` divided by {k}",
    "both": "`{q}` is the quotient and `{r}` the remainder of `{x}` divided by {k}",
}
NUM = {
    False: "`{x}` is an unsigned number (0 to {top}).",
    True: "`{x}` is a two's-complement signed number ({lo} to {top}). The quotient rounds toward zero and the "
    "remainder takes the sign of `{x}` (or is 0), so `{x}` = quotient * {k} + remainder; results are driven in two's "
    "complement.",
}
PHRASES = (
    "Behaviour (purely combinational): {num} {what}. Example: {x} = {ex} gives {exs}.",
    "There is no clock; the outputs follow the input combinationally. {num} Drive the outputs so that {what}. For "
    "instance, when {x} is {ex}, {exs}.",
    "Combinational logic only. {what}, where {num_lc} Worked example: {x} = {ex} -> {exs}.",
)


def build(p, surface, stimulus, module_name):
    n, k = p["n"], p["k"]
    ports = surface.choice([("x", "q", "r"), ("dividend", "quot", "rem"), ("a", "y", "m"), ("din", "div", "mod")])
    x, q, r = ports
    qw, rw = out_widths(p)
    module = module_name(surface, identity(NAME, p))
    outs = [(q, qw)] * (p["out"] in ("quotient", "both")) + [(r, rw)] * (p["out"] in ("remainder", "both"))
    lo, top = (-(1 << (n - 1)), (1 << (n - 1)) - 1) if p["signed"] else (0, mask(n))
    ex = stimulus.getrandbits(n)
    if p["signed"] and not ex >> (n - 1):
        ex |= 1 << (n - 1)  # a negative example shows the rounding rule
    v = value(p, ex)
    qv = abs(v) // k * (-1 if v < 0 else 1)
    parts = [f"{q} = {qv}"] * (p["out"] in ("quotient", "both")) + [f"{r} = {v - qv * k}"] * (
        p["out"] in ("remainder", "both")
    )
    num = NUM[p["signed"]].format(x=x, lo=lo, top=top, k=k)
    what = WHAT[p["out"]].format(x=x, q=q, r=r, k=k)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(x, n)], outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            num=num, num_lc=num[0].lower() + num[1:], what=what, x=x, ex=f"{n}'d{ex}" + (f" ({v})" if v < 0 else ""),
            exs=" and ".join(parts),
        )
        + "\n"
    )

    def vec(word):
        qv, rv = golden(p, word)
        want = {q: qv, r: rv}
        return ({x: word}, {port: want[port] for port, _ in outs})

    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(w) for w in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        corners = [0, 1, mask(n), 1 << (n - 1), mask(n - 1), k - 1, k, k + 1]
        corners += [(m * k + d) & mask(n) for m in (1, 2, 3, mask(n) // k) for d in (-1, 0, 1)]
        corners += [(-(m * k) + d) & mask(n) for m in (1, 2, 3) for d in (-1, 0, 1)]
        vectors = [vec(w) for w in corners] + [vec(stimulus.getrandbits(n)) for _ in range(700)]
        big = [vec(stimulus.getrandbits(n)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(x, n)],
        outputs=outs,
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
