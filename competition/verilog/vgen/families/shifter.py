"""Barrel shifter: rotate, logical shift or arithmetic right shift of an N-bit word by a variable amount."""

from vgen.items import Item, identity, mask, spec_ports

NAME = "shifter"
HELDOUT = False
REGIONS = {"train": [*range(4, 9), *range(17, 33)], "eval": range(9, 17)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("n", range(4, 33))
EXHAUSTIVE_MAX = 10  # data bits + amount bits


def draw(rng, region):
    kind = rng.choice(["rotate", "logical", "arith"])
    return {
        "n": rng.choice(REGIONS[region]),
        "kind": kind,
        "dir": "right" if kind == "arith" else rng.choice(["left", "right"]),
    }


def _amt_width(n):
    return (n - 1).bit_length()


def golden(p, x, s):
    n = p["n"]
    if p["kind"] == "rotate":
        s %= n
        if s == 0:
            return x
        if p["dir"] == "left":
            return ((x << s) | (x >> (n - s))) & mask(n)
        return ((x >> s) | (x << (n - s))) & mask(n)
    if p["kind"] == "logical":
        return (x << s) & mask(n) if p["dir"] == "left" else x >> s
    signed = x - (1 << n) if x >> (n - 1) else x
    return (signed >> s) & mask(n)


def rtl(p, module, ports, bug=None):
    n, w, kind = p["n"], _amt_width(p["n"]), p["kind"]
    xin, s, y = ports
    left = (p["dir"] == "left") != (bug == "dir_swap")
    pow2 = n == 1 << w
    amt = s
    if bug == "drop_amt_msb":
        amt = f"{{1'b0, {s}[{w - 2}:0]}}"
    if bug == "drop_amt_lsb":
        amt = f"{{{s}[{w - 1}:1], 1'b0}}"
    lines = []
    wrap = (kind == "rotate") != (bug in ("no_mod", "mod_amt"))
    if wrap and not pow2:
        lines.append(f"  wire [{w - 1}:0] r = ({amt} >= {w}'d{n}) ? {amt} - {w}'d{n} : {amt};")
    else:
        lines.append(f"  wire [{w - 1}:0] r = {amt};")
    sh = "({1'b0, r} + 1'b1)" if bug == "amt_plus1" else "r"
    if kind == "rotate" and bug != "as_shift":
        if left:
            src = f"{{{xin}, {xin}[{n - 2}:0]}}" if bug == "concat_skew" else f"{{{xin}, {xin}}}"
            top = 2 * n - 2 if bug == "concat_skew" else 2 * n - 1
            lines.append(f"  wire [{top}:0] d = {src} << {sh};")
            lines.append(f"  assign {y} = d[{top}:{top - n + 1}];")
        else:
            src = f"{{{xin}[{n - 1}:1], {xin}}}" if bug == "concat_skew" else f"{{{xin}, {xin}}}"
            top = 2 * n - 2 if bug == "concat_skew" else 2 * n - 1
            lines.append(f"  wire [{top}:0] d = {src} >> {sh};")
            lines.append(f"  assign {y} = d[{n - 1}:0];")
    else:
        # The fill: zeros for a logical shift (and for a rotate planted as a plain shift), sign copies for arithmetic.
        if kind == "arith" and not left:
            fill = {"fill_zero": "1'b0", "fill_ones": "1'b1", "sign_bit": f"{xin}[{n - 2}]"}.get(
                bug, f"{xin}[{n - 1}]"
            )
        elif bug == "fill_ones":
            fill = "1'b1"
        elif bug == "fill_edge":
            fill = f"{xin}[0]" if left else f"{xin}[{n - 1}]"
        else:
            fill = "1'b0"
        if left:
            lines.append(f"  wire [{2 * n - 1}:0] d = {{{xin}, {{{n}{{{fill}}}}}}} << {sh};")
            lines.append(f"  assign {y} = d[{2 * n - 1}:{n}];")
        else:
            # Two words of fill: an amount of up to 2N - 1 still sees fill bits above the data.
            lines.append(f"  wire [{3 * n - 1}:0] d = {{{{{2 * n}{{{fill}}}}}, {xin}}} >> {sh};")
            lines.append(f"  assign {y} = d[{n - 1}:0];")
    return (
        f"module {module} (\n    input [{n - 1}:0] {xin},\n    input [{w - 1}:0] {s},\n"
        f"    output [{n - 1}:0] {y}\n);\n" + "\n".join(lines) + "\nendmodule\n"
    )


def bugs(p):
    out = ["dir_swap", "amt_plus1", "drop_amt_msb", "drop_amt_lsb"]
    out += {
        "rotate": ["as_shift", "concat_skew"],
        "logical": ["fill_ones", "fill_edge"],
        "arith": ["fill_zero", "fill_ones", "sign_bit"],
    }[p["kind"]]
    top = mask(_amt_width(p["n"]))
    # A rotate by exactly N through the doubled word is the identity, so no_mod needs an amount above N.
    if p["kind"] == "rotate" and top > p["n"]:
        out.append("no_mod")
    if p["kind"] != "rotate" and top >= p["n"]:
        out.append("mod_amt")
    return out


def _behaviour(p, x, s, y):
    n, d = p["n"], p["dir"]
    big = p["n"] != 1 << _amt_width(n)
    if p["kind"] == "rotate":
        rule = (
            f"bit (i + {s}) mod {n} of `{x}` becomes bit i of `{y}`"
            if d == "right"
            else f"bit i of `{x}` becomes bit (i + {s}) mod {n} of `{y}`"
        )
        text = f"`{y}` is `{x}` rotated {d} by `{s}` positions ({rule}); no bits are lost."
        if big:
            text += f" Amounts of {n} or more rotate by `{s}` - {n}."
        return text
    if p["kind"] == "logical":
        end = "low (bit 0)" if d == "left" else "high (bit " + str(n - 1) + ")"
        text = (
            f"`{y}` is `{x}` shifted {d} by `{s}` positions (a logical shift): zeros enter at the {end} end and bits "
            f"moved past the other end are lost."
        )
        if big:
            text += f" Amounts of {n} or more give {y} = 0."
        return text
    text = (
        f"`{y}` is `{x}`, read as a two's-complement number, shifted right by `{s}` positions (an arithmetic "
        f"shift): every vacated high bit receives a copy of the sign bit `{x}[{n - 1}]`, and bits shifted out of "
        f"bit 0 are lost."
    )
    if big:
        text += f" Amounts of {n} or more fill all of `{y}` with the sign bit."
    return text


PHRASES = (
    "Behaviour (purely combinational): {what} `{s}` is an unsigned amount from 0 to {smax}. "
    "Example: {x} = {n}'b{ex}, {s} = {es} gives {y} = {n}'b{ey}.",
    "A combinational shift unit with no clock. {what} Treat `{s}` as unsigned (0 to {smax}). "
    "For instance, {x} = {n}'b{ex} and {s} = {es} produce {y} = {n}'b{ey}.",
    "No clock; the output follows the inputs. `{s}` (unsigned, 0 to {smax}) selects the amount. {what} "
    "Worked example: {x} = {n}'b{ex}, {s} = {es} -> {y} = {n}'b{ey}.",
)


def build(p, surface, stimulus, module_name):
    n, w = p["n"], _amt_width(p["n"])
    ports = surface.choice([("x", "s", "y"), ("data", "amt", "out"), ("din", "sh", "dout"), ("a", "k", "q")])
    xin, s, y = ports
    module = module_name(surface, identity(NAME, p))
    ex = stimulus.getrandbits(n) | (1 << (n - 1)) | 1  # both ends set, so the example shows the fill and the wrap
    es = stimulus.randrange(1, n)
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", [(xin, n), (s, w)], [(y, n)])
        + "\n\n"
        + surface.choice(PHRASES).format(
            what=_behaviour(p, xin, s, y),
            x=xin,
            s=s,
            y=y,
            n=n,
            smax=mask(w),
            ex=f"{ex:0{n}b}",
            es=es,
            ey=f"{golden(p, ex, es):0{n}b}",
        )
        + "\n"
    )

    def vec(x, sv):
        return ({xin: x, s: sv}, {y: golden(p, x, sv)})

    if n + w <= EXHAUSTIVE_MAX:
        vectors, big = [vec(x, sv) for x in range(1 << n) for sv in range(1 << w)], None
        stimulus.shuffle(vectors)
    else:
        alt = int("10" * n, 2) & mask(n)
        corners = [0, mask(n), 1, 1 << (n - 1), alt, alt >> 1, mask(n) >> 1, mask(n) ^ 1]
        vectors = [vec(x, sv) for x in corners for sv in range(1 << w)]
        vectors += [vec(stimulus.getrandbits(n), stimulus.getrandbits(w)) for _ in range(700)]
        big = [vec(stimulus.getrandbits(n), stimulus.getrandbits(w)) for _ in range(4000)]
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=[(xin, n), (s, w)],
        outputs=[(y, n)],
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
