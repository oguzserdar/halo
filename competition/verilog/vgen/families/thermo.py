"""Code converters from a k-bit binary value: thermometer code (2^k - 1 bits) or a one-hot decoder with enable."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "thermo"
HELDOUT = False
REGIONS = {"train": range(2, 5), "eval": range(5, 7)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("k", range(2, 7))
MIN_CHECKS = 32  # small input spaces are repeated (exhaustively, in shuffled order) up to this many checks


def draw(rng, region):
    variant = rng.choice(["thermo", "decoder"])
    return {
        "k": rng.choice(REGIONS[region]),
        "variant": variant,
        "en_low": rng.choice([False, True]) if variant == "decoder" else False,
    }


def _out_width(p):
    return (1 << p["k"]) - (1 if p["variant"] == "thermo" else 0)


def golden(p, x, en=1):
    if p["variant"] == "thermo":
        return (1 << x) - 1
    active = en == (0 if p["en_low"] else 1)
    return (1 << x) if active else 0


def rtl(p, module, ports, bug=None):
    k, m = p["k"], _out_width(p)
    xin, en, y = ports
    if bug == "drop_msb":
        val = f"{{1'b0, {xin}[{k - 2}:0]}}"
    elif bug == "drop_lsb":
        val = f"{{{xin}[{k - 1}:1], 1'b0}}"
    else:
        val = xin
    if p["variant"] == "thermo":
        cmp = {
            "off_ge": f"{val} >= i",
            "off_gt1": f"{val} > i + 1",
            "edge_only": f"{val} == i + 1",
            "signed_cmp": f"$signed({val}) > i",
        }.get(bug, f"{val} > i")
        pos = f"{m - 1} - i" if bug == "reversed" else "i"
        body = f"    for (i = 0; i < {m}; i = i + 1)\n      {y}[{pos}] = ({cmp});\n"
        return (
            f"module {module} (\n    input [{k - 1}:0] {xin},\n    output reg [{m - 1}:0] {y}\n);\n"
            f"  integer i;\n  always @* begin\n{body}  end\nendmodule\n"
        )
    low = p["en_low"] != (bug == "en_polarity")
    cond = f"!{en}" if low else en
    idx = {"plus1": f"{val} + 1'b1", "reversed": f"~{val}"}.get(bug, val)
    set_bit = f"{y}[{idx}] = 1'b1;"
    body = f"    {set_bit}\n" if bug == "no_enable" else f"    if ({cond}) {set_bit}\n"
    return (
        f"module {module} (\n    input [{k - 1}:0] {xin},\n    input {en},\n    output reg [{m - 1}:0] {y}\n);\n"
        f"  always @* begin\n    {y} = {m}'d0;\n{body}  end\nendmodule\n"
    )


def bugs(p):
    if p["variant"] == "thermo":
        return ["off_ge", "off_gt1", "edge_only", "signed_cmp", "reversed", "drop_msb", "drop_lsb"]
    return ["no_enable", "en_polarity", "plus1", "reversed", "drop_msb", "drop_lsb"]


THERMO_PHRASES = (
    "Behaviour (purely combinational): `{y}` is the thermometer code of the unsigned value `{x}`: its lowest `{x}` "
    "bits are 1 and the remaining bits are 0, so bit i of `{y}` is 1 exactly when {x} > i (i = 0 to {top}). "
    "Example: {x} = {ex} gives {y} = {m}'b{ey}.",
    "Convert the unsigned {k}-bit number on `{x}` (0 to {xmax}) to a {m}-bit thermometer code on `{y}`: the number "
    "of 1 bits equals the value, and they fill `{y}` from bit 0 upwards with no gaps. No clock. "
    "For instance, {x} = {ex} produces {y} = {m}'b{ey}.",
    "Combinational logic only. For each i from 0 to {top}, drive `{y}`[i] = 1 if the unsigned value of `{x}` is "
    "greater than i, else 0 (so {x} = 0 gives all zeros and {x} = {xmax} gives all ones). "
    "Worked example: {x} = {ex} -> {y} = {m}'b{ey}.",
)
DECODER_PHRASES = (
    "Behaviour (purely combinational): when `{en}` is {act}, exactly one bit of `{y}` is 1, the bit whose position "
    "equals the unsigned value of `{x}` (bit 0 for {x} = 0, bit {top} for {x} = {top}); when `{en}` is {inact}, "
    "`{y}` is all zeros. Example: {en} = {act}, {x} = {ex} gives {y} = {m}'b{ey}.",
    "Decode the unsigned {k}-bit value on `{x}` into {m} output lines: `{y}`[i] is 1 exactly when `{en}` = {act} "
    "and {x} == i. The enable `{en}` is active {lvl}; with it at {inact} every bit of `{y}` is 0. No clock. "
    "For instance, {x} = {ex} with {en} = {act} produces {y} = {m}'b{ey}.",
    "Combinational logic only. `{en}` is an active-{lvl} enable. While enabled ({en} = {act}), drive `{y}` with a "
    "single 1 at bit position `{x}` (read as unsigned, 0 to {top}) and 0 everywhere else; while disabled "
    "({en} = {inact}) drive all {m} bits of `{y}` to 0. Worked example: {en} = {act}, {x} = {ex} -> {y} = {m}'b{ey}.",
)


def build(p, surface, stimulus, module_name):
    k, m = p["k"], _out_width(p)
    if p["variant"] == "thermo":
        xin, y = surface.choice([("x", "y"), ("value", "bars"), ("code", "level"), ("a", "q")])
        en = None
    else:
        xin, en, y = surface.choice(
            [("x", "en", "y"), ("sel", "enable", "out"), ("addr", "ena", "lines"), ("a", "g", "q")]
        )
        if p["en_low"]:
            en += "_n"
    ports = (xin, en, y)
    module = module_name(surface, identity(NAME, p))
    ex = stimulus.randrange(1, mask(k))
    act, inact = ("0", "1") if p["en_low"] else ("1", "0")
    if p["variant"] == "thermo":
        inputs = [(xin, k)]
        text = surface.choice(THERMO_PHRASES)
    else:
        inputs = [(xin, k), (en, 1)]
        text = surface.choice(DECODER_PHRASES)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", inputs, [(y, m)])
        + "\n\n"
        + text.format(
            x=xin,
            y=y,
            en=en,
            k=k,
            m=m,
            top=m - 1,
            xmax=mask(k),
            ex=ex,
            ey=f"{golden(p, ex, int(act)):0{m}b}",
            act=act,
            inact=inact,
            lvl="low" if p["en_low"] else "high",
        )
        + "\n"
    )

    if p["variant"] == "thermo":
        space = [({xin: x}, {y: golden(p, x)}) for x in range(1 << k)]
    else:
        space = [({xin: x, en: e}, {y: golden(p, x, e)}) for x in range(1 << k) for e in (0, 1)]
    vectors = []
    while len(vectors) < MIN_CHECKS:
        block = list(space)
        stimulus.shuffle(block)
        vectors += block
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=inputs,
        outputs=[(y, m)],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=None,
    )
