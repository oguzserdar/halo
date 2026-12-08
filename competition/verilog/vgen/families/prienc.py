"""Priority encoder: the position (or a one-hot mask) of the highest- or lowest-numbered set bit, plus a valid bit."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "prienc"
HELDOUT = False
REGIONS = {"train": range(4, 11), "eval": range(11, 17)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(4, 17))
EXHAUSTIVE_MAX = 10


def draw(rng, region):
    return {
        "n": rng.choice(REGIONS[region]),
        "prio": rng.choice(["high", "low"]),
        "out": rng.choice(["index", "onehot"]),
    }


def _width(n):
    return (n - 1).bit_length()


def _winner(p, x):
    if x == 0:
        return None
    return x.bit_length() - 1 if p["prio"] == "high" else (x & -x).bit_length() - 1


def golden(p, x):
    """(index or one-hot word, valid)."""
    i = _winner(p, x)
    if i is None:
        return 0, 0
    return (i if p["out"] == "index" else 1 << i), 1


def rtl(p, module, ports, bug=None):
    n, w = p["n"], _width(p["n"])
    xin, res, v = ports
    high = (p["prio"] == "high") != (bug == "wrong_side")
    lo = 1 if bug == "skip_bottom" else 0
    hi = n - 2 if bug == "skip_top" else n - 1
    # Later loop iterations overwrite earlier ones, so the scan ends on the bit that has priority.
    loop = f"for (i = {lo}; i <= {hi}; i = i + 1)" if high else f"for (i = {hi}; i >= {lo}; i = i - 1)"
    if p["out"] == "index":
        decl = f"    output reg [{w - 1}:0] {res}"
        init = f"{{{w}{{1'b1}}}}" if bug == "empty_default" else f"{w}'d0"
        if bug == "or_accum":
            hit = f"{res} = {res} | i;"
        elif bug == "idx_plus1":
            hit = f"{res} = i + 1;"
        else:
            hit = f"{res} = i;"
        tail = f"    {res}[{w - 1}] = 1'b0;\n" if bug == "drop_idx_msb" else ""
    else:
        decl = f"    output reg [{n - 1}:0] {res}"
        init = f"{n}'d1" if bug == "empty_default" else f"{n}'d0"
        pos = f"{n - 1} - i" if bug == "reversed_grant" else "i"
        clear = "" if bug == "no_clear" else f"{res} = {n}'d0; "
        hit = f"{clear}{res}[{pos}] = 1'b1;"
        tail = ""
    if bug == "valid_last":
        body = f"      begin\n        if ({xin}[i]) {hit}\n        {v} = {xin}[i];\n      end\n"
    else:
        body = f"      if ({xin}[i]) begin\n        {hit}\n        {v} = 1'b1;\n      end\n"
    return (
        f"module {module} (\n    input [{n - 1}:0] {xin},\n{decl},\n    output reg {v}\n);\n"
        f"  integer i;\n  always @* begin\n    {res} = {init};\n    {v} = 1'b0;\n"
        f"    {loop}\n{body}{tail}  end\nendmodule\n"
    )


def bugs(p):
    common = ["wrong_side", "skip_top", "skip_bottom", "valid_last", "empty_default"]
    if p["out"] == "index":
        return common + ["or_accum", "idx_plus1", "drop_idx_msb"]
    return common + ["no_clear", "reversed_grant"]


PHRASES = (
    "Behaviour (purely combinational): {what} When `{x}` is all zeros, `{v}` is 0 and `{r}` is {empty}. "
    "Example: {x} = {n}'b{ex} gives {r} = {exr}, {v} = 1.",
    "Combinational priority logic over the {n} request bits of `{x}` (bit 0 is the least significant). "
    "The {side} set bit has priority. {what} If no bit of `{x}` is set, drive `{v}` = 0 and `{r}` = {empty}. "
    "For instance, {x} = {n}'b{ex} produces {r} = {exr} and {v} = 1.",
    "No clock. `{v}` is 1 exactly when at least one bit of `{x}` is 1. {what} With `{x}` = 0 the outputs are "
    "`{v}` = 0 and `{r}` = {empty}. Worked example: {x} = {n}'b{ex} -> {r} = {exr}, {v} = 1.",
)


def build(p, surface, stimulus, module_name):
    n, w = p["n"], _width(p["n"])
    xin, idx, hot, v = surface.choice(
        [("req", "idx", "grant", "valid"), ("x", "pos", "sel", "any"), ("din", "y", "y", "nz"), ("a", "enc", "q", "v")]
    )
    res = idx if p["out"] == "index" else hot
    ports = (xin, res, v)
    module = module_name(surface, identity(NAME, p))
    side = "highest-numbered (most significant)" if p["prio"] == "high" else "lowest-numbered (least significant)"
    if p["out"] == "index":
        what = (
            f"When some bit of `{xin}` is 1, `{v}` is 1 and `{res}` is the bit position (0 to {n - 1}) of the {side} "
            f"1 bit of `{xin}`; all other 1 bits are ignored."
        )
        empty = "0"
    else:
        what = (
            f"When some bit of `{xin}` is 1, `{v}` is 1 and `{res}` has exactly one bit set: the bit at the same "
            f"position as the {side} 1 bit of `{xin}`; all other 1 bits of `{xin}` are ignored."
        )
        empty = "all zeros"
    # An example with at least two set bits, so it shows which one wins.
    i, j = stimulus.sample(range(n), 2)
    ex = stimulus.getrandbits(n) | 1 << i | 1 << j
    exr = golden(p, ex)[0]
    exr_text = str(exr) if p["out"] == "index" else f"{n}'b{exr:0{n}b}"
    outs = [(res, w if p["out"] == "index" else n), (v, 1)]
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(xin, n)], outs)
        + "\n\n"
        + surface.choice(PHRASES).format(
            what=what, x=xin, r=res, v=v, n=n, empty=empty, side=side.split(" ")[0], ex=f"{ex:0{n}b}", exr=exr_text
        )
        + "\n"
    )

    def vec(x):
        r, vv = golden(p, x)
        return ({xin: x}, {res: r, v: vv})

    def rand():
        r = stimulus.random()
        x = stimulus.getrandbits(n)
        if r < 0.35:  # random length of leading zeros: exercises every position under high priority
            return x & mask(stimulus.randrange(1, n + 1))
        if r < 0.7:  # random length of trailing zeros: the same for low priority
            return (x << stimulus.randrange(n)) & mask(n)
        return x

    if n <= EXHAUSTIVE_MAX:
        vectors, big = [vec(x) for x in range(1 << n)], None
        stimulus.shuffle(vectors)
    else:
        corners = [0, mask(n)] + [1 << i for i in range(n)] + [mask(n) ^ (1 << i) for i in range(n)]
        corners += [(1 << i) | (stimulus.getrandbits(n) & mask(i)) for i in range(n)]
        corners += [((stimulus.getrandbits(n) << (i + 1)) | (1 << i)) & mask(n) for i in range(n)]
        vectors = [vec(x) for x in corners] + [vec(rand()) for _ in range(700)]
        big = [vec(rand()) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(xin, n)],
        outputs=outs,
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
