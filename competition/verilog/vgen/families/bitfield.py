"""Bit-field extract (zero- or sign-extended) or insert at a fixed position of an N-bit word.

Validation family: never generated for training and never in the official eval (operations.json, split val).
"""

from vgen.items import Item, identity, mask, spec_ports

NAME = "bitfield"
HELDOUT = True  # never generated for training
WIDTHS = range(8, 17)
EXHAUSTIVE_MAX = 10


def draw(rng, region):
    n = rng.choice(WIDTHS)
    w = rng.randrange(2, n - 2)
    return {"n": n, "w": w, "lo": rng.randrange(1, n - w), "op": rng.choice(["extract", "sext", "insert"])}


def golden(p, x, v=0):
    n, w, lo = p["n"], p["w"], p["lo"]
    field = x >> lo & mask(w)
    if p["op"] == "extract":
        return field
    if p["op"] == "sext":
        return field | (mask(n) ^ mask(w) if field >> (w - 1) else 0)
    return x & ~(mask(w) << lo) & mask(n) | v << lo


def rtl(p, module, ports, bug=None):
    n, w, lo = p["n"], p["w"], p["lo"]
    x, v, y = ports
    lo = {"lo_up": lo + 1, "lo_down": lo - 1}.get(bug, lo)
    hi = lo + w - 1 - (bug == "narrow")
    if p["op"] == "insert":
        keep = f"{x}[{n - 1}:{hi + 1}]" if hi + 1 <= n - 1 else ""
        low = f"{x}[{lo - 1}:0]" if lo >= 1 else ""
        field = f"{v}[{hi - lo}:0]"
        if bug == "reverse":
            field = "{" + ", ".join(f"{v}[{i}]" for i in range(w)) + "}"
        if bug == "or_merge":
            expr = f"{x} | ({{{{{n - w}{{1'b0}}}}, {v}}} << {lo})"
        elif bug == "no_low":
            expr = "{" + ", ".join(part for part in (keep, field, f"{lo}'d0") if part) + "}"
        else:
            expr = "{" + ", ".join(part for part in (keep, field, low) if part) + "}"
        if bug == "narrow":
            # One field bit too few: the top field position keeps the old bit of the word.
            expr = "{" + ", ".join(part for part in (f"{x}[{n - 1}:{hi + 1}]", f"{v}[{w - 2}:0]", low) if part) + "}"
        head = f"    input [{n - 1}:0] {x},\n    input [{w - 1}:0] {v},\n    output [{n - 1}:0] {y}"
        return f"module {module} (\n{head}\n);\n  assign {y} = {expr};\nendmodule\n"
    field = f"{x}[{hi}:{lo}]"
    if bug == "reverse":
        field = "{" + ", ".join(f"{x}[{i}]" for i in range(lo, hi + 1)) + "}"
    width = n if p["op"] == "sext" else w
    if p["op"] == "sext":
        sign = f"{x}[{hi - 1 if bug == 'sign_bit' else hi}]"
        pad = n - (hi - lo + 1)
        expr = f"{{{{{pad}{{{sign}}}}}, {field}}}" if bug != "zero_ext" else f"{{{pad}'d0, {field}}}"
    elif bug == "lsb_zero":
        expr = f"{{{x}[{hi}:{lo + 1}], 1'b0}}"
    elif bug == "lsb_from_below":
        expr = f"{{{x}[{hi}:{lo + 1}], {x}[{lo - 1}]}}"
    else:
        expr = field if bug != "narrow" else f"{{1'b0, {field}}}"
    head = f"    input [{n - 1}:0] {x},\n    output [{width - 1}:0] {y}"
    return f"module {module} (\n{head}\n);\n  assign {y} = {expr};\nendmodule\n"


def bugs(p):
    common = ["lo_up", "lo_down", "narrow", "reverse"]
    if p["op"] == "insert":
        return common + ["or_merge", "no_low"]
    if p["op"] == "sext":
        return common + ["sign_bit", "zero_ext"]
    return common + ["lsb_zero", "lsb_from_below"]


WHAT = {
    "extract": "`{y}` is the {w}-bit field `{x}[{hi}:{lo}]`: `{y}[0]` is `{x}[{lo}]` and `{y}[{wt}]` is `{x}[{hi}]`.",
    "sext": "`{y}` is the {w}-bit field `{x}[{hi}:{lo}]` sign-extended to {n} bits: the low {w} bits of `{y}` are "
    "`{x}[{hi}:{lo}]` (`{y}[0]` is `{x}[{lo}]`) and every higher bit of `{y}` copies `{x}[{hi}]`.",
    "insert": "`{y}` equals `{x}` except in bits {hi} down to {lo}, which hold `{v}` instead (`{y}[{lo}]` is "
    "`{v}[0]`, `{y}[{hi}]` is `{v}[{wt}]`); every other bit of `{y}` is the same bit of `{x}`.",
}
PHRASES = (
    "Behaviour (purely combinational): {what} Example: {ex}.",
    "There is no clock; the output follows the inputs combinationally. {what} For instance, {ex}.",
    "Combinational logic only. {what} Worked example: {ex}.",
)


def build(p, surface, stimulus, module_name):
    n, w, lo = p["n"], p["w"], p["lo"]
    hi = lo + w - 1
    ports = surface.choice([("x", "v", "y"), ("word", "field", "out"), ("a", "b", "q"), ("din", "val", "dout")])
    x, v, y = ports
    module = module_name(surface, identity(NAME, p))
    insert = p["op"] == "insert"
    ins = [(x, n)] + ([(v, w)] if insert else [])
    outs = [(y, n if p["op"] != "extract" else w)]
    ex_x, ex_v = stimulus.getrandbits(n), stimulus.getrandbits(w)
    if p["op"] == "sext":
        ex_x |= 1 << hi  # a negative field shows the extension
    ey = golden(p, ex_x, ex_v)
    ex = f"{x} = {n}'b{ex_x:0{n}b}" + (f", {v} = {w}'b{ex_v:0{w}b}" if insert else "")
    ex += f" gives {y} = {outs[0][1]}'b{ey:0{outs[0][1]}b}"
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", ins, outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            what=WHAT[p["op"]].format(x=x, v=v, y=y, n=n, w=w, lo=lo, hi=hi, wt=w - 1), ex=ex
        )
        + "\n"
    )

    def vec(a, b=0):
        return ({x: a, **({v: b} if insert else {})}, {y: golden(p, a, b)})

    bits = n + (w if insert else 0)
    if bits <= EXHAUSTIVE_MAX:
        vectors = [vec(a >> (w if insert else 0), a & mask(w) if insert else 0) for a in range(1 << bits)]
        big = None
        stimulus.shuffle(vectors)
    else:
        corners = [vec(0, 0), vec(mask(n), mask(w)), vec(mask(n), 0), vec(0, mask(w))]
        corners += [vec(1 << i, 1 << (i % w)) for i in range(n)] + [vec(mask(n) ^ 1 << i, mask(w)) for i in range(n)]
        vectors = corners + [vec(stimulus.getrandbits(n), stimulus.getrandbits(w)) for _ in range(500)]
        big = [vec(stimulus.getrandbits(n), stimulus.getrandbits(w)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=ins,
        outputs=outs,
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
