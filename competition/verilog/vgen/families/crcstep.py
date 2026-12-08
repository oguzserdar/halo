"""One step of a bitwise CRC: fold a 1..4-bit data chunk into a W-bit CRC register, MSB-first or reflected."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "crcstep"
HELDOUT = False
REGIONS = {"train": range(4, 9), "eval": range(9, 17)}
EXHAUSTIVE_MAX = 10  # total input bits (crc_in + data) up to which the bench is exhaustive


def draw(rng, region):
    w = rng.choice(REGIONS[region])
    return {
        "w": w,
        "poly": rng.getrandbits(w - 1) << 1 | 1,
        "k": rng.randint(1, 4),
        "order": rng.choice(["msb", "lsb"]),
    }


def refusal(p):
    """A 4-bit CRC step has an output bit that is the XOR of the two operands' low bits, bit 0 of a 4-bit absolute
    difference (a held-out function); that width is never drawn."""
    if p["w"] == 4:
        return "crcstep: 4-bit CRC step refused: an output bit is bit 0 of a 4-bit absolute difference"
    return None


def validate(p, region):
    """Raise ValueError unless ``p`` is a draw() for ``region``: exact fields and types, an odd polynomial below
    2**w."""
    w, poly = p.get("w"), p.get("poly")
    ok = (
        set(p) == {"w", "poly", "k", "order"}
        and type(w) is int and w in REGIONS[region]
        and type(poly) is int and poly & 1 and 0 < poly < 1 << w
        and type(p["k"]) is int and 1 <= p["k"] <= 4
        and p["order"] in ("msb", "lsb")
    )
    if not ok:
        raise ValueError(f"crcstep: {p} is not a {region}-region draw")


def _reflect(v, w):
    return int(f"{v:0{w}b}"[::-1], 2)


def golden(p, crc, data):
    w, k = p["w"], p["k"]
    if p["order"] == "msb":
        for i in range(k - 1, -1, -1):
            fb = ((crc >> (w - 1)) ^ (data >> i)) & 1
            crc = ((crc << 1) & mask(w)) ^ (p["poly"] if fb else 0)
    else:
        rpoly = _reflect(p["poly"], w)
        for i in range(k):
            fb = (crc ^ (data >> i)) & 1
            crc = (crc >> 1) ^ (rpoly if fb else 0)
    return crc


def rtl(p, module, ports, bug=None):
    w, k, msb = p["w"], p["k"], p["order"] == "msb"
    cin, d, cout = ports
    poly = p["poly"]
    if bug == "poly_lsb":
        poly ^= 1
    if bug == "poly_mid":
        poly ^= 1 << (w // 2)
    const = poly if msb == (bug != "reflect_flip") else _reflect(poly, w)
    first = msb != (bug == "data_order")
    bit = f"{d}[i]" if k > 1 else d
    top = f"{cout}[{w - 1}]" if msb else f"{cout}[0]"
    if bug == "fb_wrong_bit":
        top = f"{cout}[{w - 2}]" if msb else f"{cout}[1]"
    fb = top if bug == "no_data" else f"{top} ^ {bit}"
    shift = f"{cout} = {{{cout}[{w - 2}:0], 1'b0}};" if msb else f"{cout} = {{1'b0, {cout}[{w - 1}:1]}};"
    xor = f"if (fb) {cout} = {cout} ^ {w}'b{const:0{w}b};"
    step = f"{xor}\n      {shift}" if bug == "xor_before_shift" else f"{shift}\n      {xor}"
    if k > 1:
        if first:
            head = f"for (i = {k - 1}; i {'>' if bug == 'loop_short' else '>='} 0; i = i - 1)"
        else:
            head = f"for (i = 0; i < {k - 1 if bug == 'loop_short' else k}; i = i + 1)"
        loop = f"    {head} begin\n      fb = {fb};\n      {step}\n    end\n"
        decl = "  integer i;\n  reg fb;\n"
    else:
        loop = f"    begin\n      fb = {fb};\n      {step}\n    end\n"
        decl = "  reg fb;\n"
    din = f"input [{k - 1}:0] {d}" if k > 1 else f"input {d}"
    return (
        f"module {module} (\n    input [{w - 1}:0] {cin},\n    {din},\n    output reg [{w - 1}:0] {cout}\n);\n"
        f"{decl}  always @* begin\n    {cout} = {cin};\n{loop}  end\nendmodule\n"
    )


def bugs(p):
    out = ["poly_lsb", "poly_mid", "fb_wrong_bit", "no_data", "xor_before_shift"]
    if _reflect(p["poly"], p["w"]) != p["poly"]:  # a palindromic polynomial is its own reflection
        out.append("reflect_flip")
    if p["k"] > 1:
        out += ["data_order", "loop_short"]
    return out


def _poly_text(poly, w):
    terms = [f"x^{w}"] + [
        f"x^{i}" if i > 1 else ("x" if i == 1 else "1") for i in range(w - 1, -1, -1) if poly >> i & 1
    ]
    return " + ".join(terms)


def _rule(p, cin, d, cout):
    w, k = p["w"], p["k"]
    poly = p["poly"]
    if k == 1:
        order = f"The single data bit `{d}` is folded in once."
    elif p["order"] == "msb":
        order = f"The {k} data bits are folded in one at a time, `{d}[{k - 1}]` first and `{d}[0]` last."
    else:
        order = f"The {k} data bits are folded in one at a time, `{d}[0]` first and `{d}[{k - 1}]` last."
    if p["order"] == "msb":
        return (
            f"MSB-first (non-reflected) CRC with generator polynomial {_poly_text(poly, w)}; the x^{w} term is "
            f"implied, so the {w}-bit polynomial constant is {w}'h{poly:X} ({w}'b{poly:0{w}b}). Start with "
            f"r = `{cin}`. {order} For each data bit b: let f = r[{w - 1}] XOR b; shift r left by one, dropping bit "
            f"{w - 1} and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `{cout}` is the "
            f"final value of r."
        )
    rp = _reflect(poly, w)
    return (
        f"LSB-first (reflected) CRC with generator polynomial {_poly_text(poly, w)}; the x^{w} term is implied, "
        f"and in reflected form the {w}-bit constant is the bit-reverse of {w}'h{poly:X}, i.e. {w}'h{rp:X} "
        f"({w}'b{rp:0{w}b}). Start with r = `{cin}`. {order} For each data bit b: let f = r[0] XOR b; shift r right "
        f"by one, dropping bit 0 and putting 0 in bit {w - 1}; then if f is 1, XOR r with the reflected constant. "
        f"`{cout}` is the final value of r."
    )


PHRASES = (
    "Behaviour (purely combinational): compute one update step of a bitwise CRC register. {rule}\n\nExample: "
    "{cin} = {w}'b{ec}, {d} = {k}'b{ed} gives {cout} = {w}'b{eo}.",
    "Combinational logic only, no clock. `{cout}` is the CRC register value after absorbing the data on `{d}` into "
    "the current value `{cin}`. {rule}\n\nFor instance, when {cin} is {w}'b{ec} and {d} is {k}'b{ed}, {cout} is "
    "{w}'b{eo}.",
    "A {w}-bit CRC next-state function ({k} data bit{s} per step), purely combinational. {rule}\n\nWorked example: "
    "{cin} = {w}'b{ec}, {d} = {k}'b{ed} -> {cout} = {w}'b{eo}.",
)


def build(p, surface, stimulus, module_name):
    w, k = p["w"], p["k"]
    ports = surface.choice(
        [("crc_in", "data", "crc_out"), ("state", "din", "next_state"), ("c", "d", "y"), ("cur", "bits", "nxt")]
    )
    cin, d, cout = ports
    module = module_name(surface, identity(NAME, p))
    ec, ed = stimulus.getrandbits(w) | 1 << (w - 1) | 1, stimulus.getrandbits(k)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(cin, w), (d, k)], [(cout, w)])
        + "\n\n"
        + surface.choice(PHRASES).format(
            rule=_rule(p, cin, d, cout),
            cin=cin,
            d=d,
            cout=cout,
            w=w,
            k=k,
            s="" if k == 1 else "s",
            ec=f"{ec:0{w}b}",
            ed=f"{ed:0{k}b}",
            eo=f"{golden(p, ec, ed):0{w}b}",
        )
        + "\n"
    )

    def vec(c, x):
        return ({cin: c, d: x}, {cout: golden(p, c, x)})

    if w + k <= EXHAUSTIVE_MAX:
        vectors, big = [vec(c, x) for c in range(1 << w) for x in range(1 << k)], None
        stimulus.shuffle(vectors)
    else:
        corners = [0, mask(w), 1, 1 << (w - 1), p["poly"], mask(w) ^ 1, mask(w) >> 1]
        vectors = [vec(c, x) for c in corners for x in range(1 << k)]
        vectors += [vec(stimulus.getrandbits(w), stimulus.getrandbits(k)) for _ in range(700)]
        big = [vec(stimulus.getrandbits(w), stimulus.getrandbits(k)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(cin, w), (d, k)],
        outputs=[(cout, w)],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
