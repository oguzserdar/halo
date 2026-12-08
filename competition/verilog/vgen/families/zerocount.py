"""Leading- or trailing-zero count of an N-bit word, or the index of its highest or lowest set bit.

A training family: it computes the same index as prienc (operations.json, operation priority_encode), so it may not
be held out while prienc trains.
"""

from vgen.items import Item, identity, mask, spec_ports

NAME = "zerocount"
HELDOUT = False
REGIONS = {"train": range(4, 11), "eval": range(11, 17)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(4, 17))
EXHAUSTIVE_MAX = 10
MODES = ("lzc", "tzc", "msb_index", "lsb_index")


def draw(rng, region):
    return {"n": rng.choice(REGIONS[region]), "mode": rng.choice(MODES), "flag": rng.choice([False, True])}


def out_width(p):
    """Counts run 0..N; indices run 0..N-1."""
    return p["n"].bit_length() if p["mode"] in ("lzc", "tzc") else (p["n"] - 1).bit_length()


def golden(p, x):
    n, mode = p["n"], p["mode"]
    if x == 0:
        v = n if mode in ("lzc", "tzc") else 0
    else:
        hi, lo = x.bit_length() - 1, (x & -x).bit_length() - 1
        v = {"lzc": n - 1 - hi, "tzc": lo, "msb_index": hi, "lsb_index": lo}[mode]
    return v, int(x == 0)


def rtl(p, module, ports, bug=None):
    n, mode, w = p["n"], p["mode"], out_width(p)
    x, y, z = ports
    count = mode in ("lzc", "tzc")
    # The last assignment in the loop wins: an ascending loop keeps the highest set bit, a descending one the lowest.
    want_high = mode in ("lzc", "msb_index")
    if bug == "wrong_end":
        want_high = not want_high
    lo, hi = (1 if bug == "skip_lsb" else 0), (n - 1 if bug == "skip_msb" else n)
    loop = f"for (i = {lo}; i < {hi}; i = i + 1)" if want_high else f"for (i = {hi - 1}; i >= {lo}; i = i - 1)"
    value = {"lzc": f"{n - 1} - i", "tzc": "i", "msb_index": "i", "lsb_index": "i"}[mode]
    if bug == "off_by_one":
        value = {"lzc": f"{n} - i", "tzc": "i + 1", "msb_index": "i + 1", "lsb_index": "i + 1"}[mode]
    default = n if count else 0
    if bug == "zero_value":
        default = n - 1
    tail = f"    {y}[{w - 1}] = 1'b0;\n" if bug == "drop_top" else ""
    lines = [
        "  integer i;",
        "  always @* begin",
        f"    {y} = {w}'d{default};",
        f"    {loop}",
        f"      if ({x}[i]{f' && i != {n // 2}' if bug == 'skip_mid' else ''}) {y} = {value};",
        tail + "  end",
    ]
    outs = f"    output reg [{w - 1}:0] {y}"
    if p["flag"]:
        cond = f"{x}[{n - 2}:0] == {n - 1}'d0" if bug == "flag_msb" else f"{x} == {n}'d0"
        lines.append(f"  assign {z} = ({cond});")
        outs += f",\n    output {z}"
    return f"module {module} (\n    input [{n - 1}:0] {x},\n{outs}\n);\n" + "\n".join(lines) + "\nendmodule\n"


def bugs(p):
    # Ignoring bit 0 changes nothing for msb_index: a lone bit 0 gives index 0, the same as the all-zero default.
    out = [
        "wrong_end",
        "skip_mid" if p["mode"] == "msb_index" else "skip_lsb",
        "skip_msb",
        "off_by_one",
        "zero_value",
        "drop_top",
    ]
    if p["flag"]:
        out.append("flag_msb")
    return out


WHAT = {
    "lzc": "the number of leading zeros of `{x}`: how many consecutive 0 bits there are starting from the most "
    "significant bit `{x}[{top}]` and going down before the first 1. When `{x}` is 0 the result is {n}.",
    "tzc": "the number of trailing zeros of `{x}`: how many consecutive 0 bits there are starting from the least "
    "significant bit `{x}[0]` and going up before the first 1. When `{x}` is 0 the result is {n}.",
    "msb_index": "the bit index (0 = least significant) of the most significant 1 bit of `{x}`, from 0 to {top}. "
    "When `{x}` is 0 there is no such bit and the result is 0.",
    "lsb_index": "the bit index (0 = least significant) of the least significant 1 bit of `{x}`, from 0 to {top}. "
    "When `{x}` is 0 there is no such bit and the result is 0.",
}

PHRASES = (
    "Behaviour (purely combinational): `{y}` is {what}{flag} Example: {x} = {n}'b{ex} gives {y} = {ey}.",
    "There is no clock; the outputs follow the input combinationally. Drive `{y}`, an unsigned number, with {what}"
    "{flag} For instance, when {x} is {n}'b{ex}, {y} is {ey}.",
    "Combinational logic only. The {w}-bit unsigned output `{y}` must hold {what}{flag} Worked example: "
    "{x} = {n}'b{ex} -> {y} = {ey}.",
)


def build(p, surface, stimulus, module_name):
    n, w = p["n"], out_width(p)
    ports = surface.choice([("x", "y", "zero"), ("data", "pos", "none"), ("word", "count", "empty"), ("a", "q", "z")])
    x, y, z = ports
    module = module_name(surface, identity(NAME, p))
    shift = stimulus.randrange(1, n - 1)
    if p["mode"] in ("lzc", "msb_index"):
        ex = (stimulus.getrandbits(n) | 1 << (n - 1)) >> shift
    else:
        ex = ((stimulus.getrandbits(n) | 1) << shift) & mask(n)
    flag = f" Also drive `{z}` with 1 when `{x}` is 0 (every bit clear), and 0 otherwise." if p["flag"] else ""
    what = WHAT[p["mode"]].format(x=x, top=n - 1, n=n)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(x, n)], [(y, w)] + ([(z, 1)] if p["flag"] else []))
        + "\n\n"
        + surface.choice(PHRASES).format(
            x=x, y=y, n=n, w=w, what=what, flag=flag, ex=f"{ex:0{n}b}", ey=golden(p, ex)[0]
        )
        + "\n"
    )

    def vec(v):
        yv, zv = golden(p, v)
        return ({x: v}, {y: yv, **({z: zv} if p["flag"] else {})})

    corners = [0, mask(n)] + [1 << i for i in range(n)] + [mask(n) ^ mask(i) for i in range(n)]
    corners += (
        [mask(i + 1) for i in range(n)]
        + [(1 << i) | 1 for i in range(n)]
        + [(1 << (n - 1)) | 1 << i for i in range(n)]
    )
    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(v) for v in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        # Uniform words almost always have a 1 in the top or bottom two bits; mask some to reach every count.
        def rand():
            v = stimulus.getrandbits(n)
            r = stimulus.random()
            if r < 0.35:
                v >>= stimulus.randrange(n)
            elif r < 0.7:
                v = (v << stimulus.randrange(n)) & mask(n)
            return v

        vectors = [vec(v) for v in corners] + [vec(rand()) for _ in range(700)]
        big = [vec(rand()) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(x, n)],
        outputs=[(y, w)] + ([(z, 1)] if p["flag"] else []),
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
