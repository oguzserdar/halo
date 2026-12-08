"""Binary to Gray code, or Gray code to binary, for an N-bit word.

Held out: never generated for training.
"""

from vgen.items import Item, identity, mask, spec_ports

NAME = "gray"
HELDOUT = True
WIDTHS = range(3, 33)
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", WIDTHS)
EXHAUSTIVE_MAX = 10


def draw(rng, region):
    return {"n": rng.choice(WIDTHS), "dir": rng.choice(["b2g", "g2b"])}


def golden(p, x):
    if p["dir"] == "b2g":
        return x ^ (x >> 1)
    y = 0
    while x:
        y ^= x
        x >>= 1
    return y


def _exprs(p, x, bug):
    """Per-bit Verilog expressions, index 0 = LSB of the output."""
    n, k = p["n"], p["n"] // 2
    if p["dir"] == "b2g":
        e = [f"{x}[{i}] ^ {x}[{i + 1}]" for i in range(n - 1)] + [f"{x}[{n - 1}]"]
        if bug == "shift_left":
            e = [f"{x}[0]"] + [f"{x}[{i}] ^ {x}[{i - 1}]" for i in range(1, n)]
        elif bug == "lsb_pass":
            e[0] = f"{x}[0]"
        elif bug == "msb_xor":
            e[n - 1] = f"{x}[{n - 1}] ^ {x}[{n - 2}]"
        elif bug == "wrap":
            e[n - 1] = f"{x}[{n - 1}] ^ {x}[0]"
        elif bug == "far":
            e = [f"{x}[{i}] ^ {x}[{i + 2}]" for i in range(n - 2)] + [f"{x}[{n - 2}]", f"{x}[{n - 1}]"]
        elif bug == "mid_xnor":
            e[k] = f"!({e[k]})"
        elif bug == "mid_pass":
            e[k] = f"{x}[{k}]"
    else:
        e = [f"^{x}[{n - 1}:{i}]" for i in range(n)]
        if bug == "from_lsb":
            e = [f"^{x}[{i}:0]" for i in range(n)]
        elif bug == "as_b2g":
            e = [f"{x}[{i}] ^ {x}[{i + 1}]" for i in range(n - 1)] + [f"{x}[{n - 1}]"]
        elif bug == "msb_xor":
            e[n - 1] = f"{x}[{n - 1}] ^ {x}[{n - 2}]"
        elif bug == "lsb_pass":
            e[0] = f"{x}[0]"
        elif bug == "exclusive":
            e = [f"^{x}[{n - 1}:{i + 1}]" for i in range(n - 1)] + ["1'b0"]
        elif bug == "mid_xnor":
            e[k] = f"!({e[k]})"
        elif bug == "mid_pass":
            e[k] = f"{x}[{k}]"
    if bug == "reverse":
        e = e[::-1]
    return e


def rtl(p, module, ports, bug=None):
    n = p["n"]
    x, y = ports
    e = _exprs(p, x, bug)
    body = ",\n    ".join(f"({t})" for t in reversed(e))
    return (
        f"module {module} (\n    input [{n - 1}:0] {x},\n    output [{n - 1}:0] {y}\n);\n"
        f"  assign {y} = {{\n    {body}\n  }};\nendmodule\n"
    )


BUGS = {
    "b2g": ("shift_left", "lsb_pass", "msb_xor", "wrap", "far", "mid_xnor", "mid_pass", "reverse"),
    "g2b": ("from_lsb", "as_b2g", "msb_xor", "lsb_pass", "exclusive", "mid_xnor", "mid_pass", "reverse"),
}

RULE = {
    "b2g": "`{y}` is the reflected binary Gray code of the unsigned binary number `{x}`: bit {top} of `{y}` equals "
    "bit {top} of `{x}`, and for every i from 0 to {top1}, `{y}[i]` = `{x}[i]` XOR `{x}[i+1]` (equivalently "
    "{y} = {x} ^ ({x} >> 1)).",
    "g2b": "`{x}` holds a reflected binary Gray code word and `{y}` is the unsigned binary number it encodes: bit "
    "{top} of `{y}` equals bit {top} of `{x}`, and for every i from {top1} down to 0, `{y}[i]` = `{y}[i+1]` XOR "
    "`{x}[i]` (so `{y}[i]` is the XOR of `{x}[{top}:i]`).",
}

PHRASES = (
    "Behaviour (purely combinational): {rule} Example: {x} = {n}'b{ex} gives {y} = {n}'b{ey}.",
    "There is no clock; the output follows the input combinationally. {rule} For instance, when {x} is {n}'b{ex}, "
    "{y} is {n}'b{ey}.",
    "Combinational logic only, {n} bits wide ({what}). {rule} Worked example: {x} = {n}'b{ex} -> {y} = {n}'b{ey}.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    ports = surface.choice([("a", "y"), ("din", "dout"), ("code_in", "code_out"), ("x", "z")])
    x, y = ports
    module = module_name(surface, identity(NAME, p))
    ex = stimulus.getrandbits(n)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(x, n)], [(y, n)])
        + "\n\n"
        + surface.choice(PHRASES).format(
            rule=RULE[p["dir"]].format(x=x, y=y, top=n - 1, top1=n - 2),
            x=x,
            y=y,
            n=n,
            what="binary to Gray code" if p["dir"] == "b2g" else "Gray code to binary",
            ex=f"{ex:0{n}b}",
            ey=f"{golden(p, ex):0{n}b}",
        )
        + "\n"
    )

    def vec(v):
        return ({x: v}, {y: golden(p, v)})

    corners = [0, mask(n)] + [1 << i for i in range(n)] + [mask(n) ^ (1 << i) for i in range(n)]
    corners += [mask(i + 1) for i in range(n)] + [mask(n) ^ mask(i + 1) for i in range(n)]
    if n <= EXHAUSTIVE_MAX:
        # n = 3 has only 8 inputs; two shuffled passes keep the bench at 16 checks or more.
        vectors, big = [vec(v) for _ in range(-(-16 >> n)) for v in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        vectors = [vec(v) for v in corners] + [vec(stimulus.getrandbits(n)) for _ in range(700)]
        big = [vec(stimulus.getrandbits(n)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(x, n)],
        outputs=[(y, n)],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in BUGS[p["dir"]]},
        big_vectors=big,
    )
