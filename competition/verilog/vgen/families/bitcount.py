"""Count the 1 (or 0) bits of an N-bit word."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "bitcount"
HELDOUT = False
REGIONS = {"train": range(4, 11), "eval": range(11, 17)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(4, 17))
EXHAUSTIVE_MAX = 10


def draw(rng, region):
    return {"n": rng.choice(REGIONS[region]), "count": rng.choice(["ones", "zeros"])}


def golden(p, x):
    ones = bin(x).count("1")
    return ones if p["count"] == "ones" else p["n"] - ones


def rtl(p, module, xin, out, bug=None):
    n, w = p["n"], p["n"].bit_length()
    want_one = (p["count"] == "ones") != (bug == "polarity")
    # `!` keeps the term 1 bit wide; `~` would widen x[i] to the sum's width first and invert every bit.
    term = f"{xin}[i]" if want_one else f"!{xin}[i]"
    lo, hi = ("1" if bug == "skip_lsb" else "0"), (f"{n - 1}" if bug == "skip_msb" else f"{n}")
    init = f"{w}'d1" if bug == "init_one" else f"{w}'d0"
    add = f"{out} + {term}" + (f" + ((i == 1) ? {term} : 1'b0)" if bug == "double_bit1" else "")
    tail = ""
    if bug == "saturate":
        tail = f"    if ({out} == {w}'d{n}) {out} = {w}'d{n - 1};\n"
    if bug == "drop_top":
        tail = f"    {out}[{w - 1}] = 1'b0;\n"
    return (
        f"module {module} (\n    input [{n - 1}:0] {xin},\n    output reg [{w - 1}:0] {out}\n);\n"
        f"  integer i;\n  always @* begin\n    {out} = {init};\n"
        f"    for (i = {lo}; i < {hi}; i = i + 1)\n      {out} = {add};\n{tail}  end\nendmodule\n"
    )


BUGS = ("polarity", "skip_lsb", "skip_msb", "init_one", "double_bit1", "saturate", "drop_top")

PHRASES = (
    "Behaviour (purely combinational): `{out}` is the number of bits of `{x}` that are {v}, from 0 to {n}. "
    "Example: {x} = {n}'b{ex} gives {out} = {exv}.",
    "`{out}` must always equal how many of the {n} bits of `{x}` are {v}. There is no clock; the output follows the "
    "input combinationally. For instance, when {x} is {n}'b{ex}, {out} is {exv}.",
    "Combinational logic only. Count the {v} bits in `{x}` and drive the count, an unsigned number between 0 and "
    "{n}, on `{out}`. Worked example: {x} = {n}'b{ex} -> {out} = {exv}.",
)


def build(p, surface, stimulus, module_name):
    n = p["n"]
    xin, out = surface.choice([("x", "n"), ("data", "count"), ("in_bits", "total"), ("a", "y")])
    module = module_name(surface, identity(NAME, p))
    ex = stimulus.getrandbits(n)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(xin, n)], [(out, n.bit_length())])
        + "\n\n"
        + surface.choice(PHRASES).format(
            out=out, x=xin, n=n, v="1" if p["count"] == "ones" else "0", ex=f"{ex:0{n}b}", exv=golden(p, ex)
        )
        + "\n"
    )

    def vec(x):
        return ({xin: x}, {out: golden(p, x)})

    corners = [0, mask(n)] + [1 << i for i in range(n)] + [mask(n) ^ (1 << i) for i in range(n)]
    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(x) for x in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        vectors = [vec(x) for x in corners] + [vec(stimulus.getrandbits(n)) for _ in range(700)]
        big = [vec(stimulus.getrandbits(n)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(xin, n)],
        outputs=[(out, n.bit_length())],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, xin, out),
        mutants={b: rtl(p, module, xin, out, b) for b in BUGS},
        big_vectors=big,
    )
