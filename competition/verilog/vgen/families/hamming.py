"""Hamming (7,4) and (15,11) encode or single-error-correcting decode, and extended SECDED (8,4).

The codeword layout is a parameter: position 1 (or position 0, the overall parity of (8,4)) at the LSB or the MSB,
and data bits placed into the non-power-of-two positions in ascending or descending order.

Held out: never generated for training.
"""

from vgen.items import MAX_CHECKS, Item, identity, mask, spec_ports

NAME = "hamming"
HELDOUT = True
CODES = {  # width, data bits, extended (SECDED)
    "7_4": (7, 4, False),
    "15_11": (15, 11, False),
    "31_26": (31, 26, False),
    "8_4": (8, 4, True),
    "16_11": (16, 11, True),
}


def refusal(p):
    """The 8-bit SECDED decoder is never drawn: its corrected flag is the parity of the input word, the low bit of a
    population count, which training computes."""
    if p["code"] == "8_4" and p["op"] == "decode":
        return "hamming: 8-bit SECDED decode refused: its corrected flag is the input parity, a training popcount bit"
    return None


def draw(rng, region):
    return {
        "code": rng.choice(sorted(CODES)),
        "op": rng.choice(["encode", "decode"]),
        "first_at": rng.choice(["lsb", "msb"]),
        "data_order": rng.choice(["asc", "desc"]),
    }


class Layout:
    """Positions 1..m of the Hamming code (plus 0 for the overall parity of SECDED) and their codeword bit indices."""

    def __init__(self, p, flip_order=False, flip_data=False):
        self.width, self.k, self.ext = CODES[p["code"]]
        self.m = self.width - 1 if self.ext else self.width  # highest position
        self.r = self.m.bit_length()  # syndrome bits
        at_lsb = (p["first_at"] == "lsb") != flip_order
        base = 0 if self.ext else 1
        self.index = {
            pos: (pos - base if at_lsb else self.width - 1 - (pos - base)) for pos in range(base, self.m + 1)
        }
        dpos = [pos for pos in range(1, self.m + 1) if pos & (pos - 1)]
        asc = (p["data_order"] == "asc") != flip_data
        self.data_pos = dpos if asc else dpos[::-1]  # data bit j sits at position data_pos[j]
        self.parity_pos = [1 << i for i in range(self.r)]

    def role(self, pos):
        if pos == 0:
            return "p0"
        if pos in self.parity_pos:
            return f"p{pos}"
        return f"d{self.data_pos.index(pos)}"

    def covered(self, i):
        """Data bits whose position has bit i set: the inputs of parity bit p(2^i)."""
        return [j for j, pos in enumerate(self.data_pos) if pos >> i & 1]


def encode(lay, d):
    word = {pos: d >> j & 1 for j, pos in enumerate(lay.data_pos)}
    for i, pp in enumerate(lay.parity_pos):
        word[pp] = sum(d >> j & 1 for j in lay.covered(i)) & 1
    if lay.ext:
        word[0] = sum(word.values()) & 1
    return sum(bit << lay.index[pos] for pos, bit in word.items())


def decode(lay, c):
    """-> (data, flags): flags is (err,) for plain codes and (corrected, double) for SECDED."""
    bit = {pos: c >> idx & 1 for pos, idx in lay.index.items()}
    s = 0
    for pos in range(1, lay.m + 1):
        if bit[pos]:
            s ^= pos
    odd = sum(bit.values()) & 1
    fix = s if (not lay.ext or odd) else 0
    data = sum((bit[pos] ^ (pos == fix)) << j for j, pos in enumerate(lay.data_pos))
    if not lay.ext:
        return data, (int(s != 0),)
    return data, (odd, int(not odd and s != 0))


def _xor(terms):
    return " ^ ".join(terms) if terms else "1'b0"


def rtl_encode(p, module, ports, bug=None):
    d, c = ports[:2]
    lay = Layout(p, flip_order=bug == "bit_order", flip_data=bug == "data_order")
    expr = {pos: f"{d}[{j}]" for j, pos in enumerate(lay.data_pos)}
    for i, pp in enumerate(lay.parity_pos):
        cov = lay.covered(0 if (bug == "wrong_cover" and i == 1) else i)
        if bug == "missing_term" and i == lay.r - 1:
            cov = cov[:-1]
        expr[pp] = _xor([f"{d}[{j}]" for j in cov])
        if bug == "invert_parity" and i == 0:
            expr[pp] = f"!({expr[pp]})"
    if bug == "swap_parity":
        expr[1], expr[2] = expr[2], expr[1]
    if lay.ext:
        if bug == "overall_data_only":
            odd = list(range(lay.k))
        else:
            # Data bit j reaches p0 once directly and once through each parity bit covering it.
            odd = [j for j, pos in enumerate(lay.data_pos) if (1 + bin(pos).count("1")) & 1]
        expr[0] = _xor([f"{d}[{j}]" for j in odd])
    by_index = {lay.index[pos]: e for pos, e in expr.items()}
    body = ",\n    ".join(f"({by_index[i]})" for i in range(lay.width - 1, -1, -1))
    return (
        f"module {module} (\n    input [{lay.k - 1}:0] {d},\n    output [{lay.width - 1}:0] {c}\n);\n"
        f"  assign {c} = {{\n    {body}\n  }};\nendmodule\n"
    )


def rtl_decode(p, module, ports, bug=None):
    c, d, f1, f2 = ports
    lay = Layout(p, flip_order=bug == "bit_order", flip_data=bug == "data_order")
    r = lay.r
    lines = [f"  wire [{r - 1}:0] s;"]
    for i in range(r):
        terms = [pos for pos in range(1, lay.m + 1) if pos >> i & 1]
        if bug == "syn_drop" and i == 0:
            terms = terms[:-1]
        lines.append(f"  assign s[{i}] = {_xor([f'{c}[{lay.index[pos]}]' for pos in terms])};")
    if lay.ext:
        lines.append(f"  wire odd = ^{c};")
    bits = []
    for pos in lay.data_pos:
        raw = f"{c}[{lay.index[pos]}]"
        target = pos
        if bug == "syn_swap":
            target = pos & ~3 | (pos & 1) << 1 | (pos >> 1 & 1)
        elif bug == "off_by_one":
            target = pos - 1
        hit = f"(s == {r}'d{target})"
        if lay.ext and bug != "no_gate":
            hit = f"(odd & {hit})"
        bits.append(raw if bug == "no_correct" else f"{raw} ^ {hit}")
    lines.append(f"  assign {d} = {{\n    " + ",\n    ".join(f"({b})" for b in reversed(bits)) + "\n  };")
    if lay.ext:
        lines.append(f"  assign {f1} = {'odd & (|s)' if bug == 'cor_partial' else 'odd'};")
        lines.append(f"  assign {f2} = {'|s' if bug == 'ded_no_parity' else '!odd & (|s)'};")
        outs = f",\n    output {f1},\n    output {f2}"
    else:
        lines.append(f"  assign {f1} = {f'|s[{r - 2}:0]' if bug == 'err_partial' else '|s'};")
        outs = f",\n    output {f1}"
    return (
        f"module {module} (\n    input [{lay.width - 1}:0] {c},\n    output [{lay.k - 1}:0] {d}{outs}\n);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )


def rtl(p, module, ports, bug=None):
    return (rtl_encode if p["op"] == "encode" else rtl_decode)(p, module, ports, bug)


def bugs(p):
    ext = CODES[p["code"]][2]
    if p["op"] == "encode":
        out = ["wrong_cover", "missing_term", "bit_order", "data_order", "invert_parity", "swap_parity"]
        return out + (["overall_data_only"] if ext else [])
    if ext:
        return [
            "no_correct",
            "syn_swap",
            "syn_drop",
            "bit_order",
            "data_order",
            "cor_partial",
            "ded_no_parity",
            "no_gate",
        ]
    return ["no_correct", "syn_swap", "off_by_one", "syn_drop", "bit_order", "data_order", "err_partial"]


def _layout_text(lay, c, d):
    rows = []
    for idx in range(lay.width - 1, -1, -1):
        pos = next(q for q, i in lay.index.items() if i == idx)
        role = lay.role(pos)
        what = (
            f"data bit `{d}[{role[1:]}]`"
            if role[0] == "d"
            else ("overall parity p0" if pos == 0 else f"parity {role}")
        )
        rows.append(f"  - `{c}[{idx}]`: position {pos}, {what}")
    eqs = []
    for i, pp in enumerate(lay.parity_pos):
        eqs.append(f"p{pp} = " + " ^ ".join(f"{d}[{j}]" for j in lay.covered(i)))
    text = "\n".join(rows) + (
        "\n\nParity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose "
        "number has bit i set):\n"
    )
    text += "\n".join(f"  - {e}" for e in eqs)
    if lay.ext:
        text += (
            f"\n  - p0 = XOR of all {lay.m} bits at positions 1..{lay.m} (so the whole {lay.width}-bit word has even "
            "parity)"
        )
    return text


INTRO = (
    "{code} {thing}. Code positions are numbered as below; the bit layout is exactly:",
    "This block is a combinational {thing} for the {code} code with this exact codeword layout:",
    "Purely combinational, no clock. It implements a {code} {thing}. Codeword bit assignment:",
)


def build(p, surface, stimulus, module_name):
    width, k, ext = CODES[p["code"]]
    lay = Layout(p)
    module = module_name(surface, identity(NAME, p))
    name = f"extended Hamming SECDED ({width},{k})" if ext else f"Hamming ({width},{k})"
    if p["op"] == "encode":
        ports = surface.choice([("data", "code"), ("msg", "word"), ("din", "enc"), ("d", "c")])
        d, c = ports
        inputs, outputs = [(d, k)], [(c, width)]
        ex = stimulus.getrandbits(k)
        behave = (
            f"`{c}` is the {name} codeword of the {k}-bit message `{d}`: every data bit is copied to its position "
            f"and every parity bit is computed from `{d}` as listed."
            f"\n\nExample: {d} = {k}'b{ex:0{k}b} gives {c} = {width}'b{encode(lay, ex):0{width}b}."
        )
    else:
        ports = surface.choice(
            [
                ("code", "data", "err", "ded"),
                ("word", "msg", "fix", "dbl"),
                ("rx", "d", "corr", "uncorr"),
                ("c_in", "d_out", "se", "de"),
            ]
        )
        c, d, f1, f2 = ports
        inputs = [(c, width)]
        outputs = [(d, k), (f1, 1)] + ([(f2, 1)] if ext else [])
        syn = (
            f"Let the syndrome s be the {lay.r}-bit XOR of the position numbers (1..{lay.m}) of every 1 bit of `{c}` "
            f"at positions 1..{lay.m}; equivalently bit i of s is the XOR of all bits at positions whose number has "
            "bit i set, parity bits included."
        )
        if ext:
            rule = (
                f" Let P be the XOR of all {width} bits of `{c}`.\n"
                f"  - P = 1: a single error is assumed. `{f1}` = 1, `{f2}` = 0. If s != 0 the bit at position s is "
                f"flipped before the data bits are read out; if s = 0 the error is in p0 and the data is unaffected.\n"
                f"  - P = 0 and s != 0: an uncorrectable double error. `{f1}` = 0, `{f2}` = 1, and `{d}` is the "
                f"received data bits unchanged.\n"
                f"  - P = 0 and s = 0: no error. `{f1}` = 0, `{f2}` = 0, `{d}` is the received data bits."
            )
        else:
            rule = (
                f" If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, "
                f"and `{f1}` = 1; if s = 0, `{f1}` = 0. `{d}` is the {k} data bits read from the "
                "corrected word."
            )
        base = encode(lay, stimulus.getrandbits(k))
        flips = stimulus.sample(range(width), 2 if ext else 1)
        ex = base
        for f in flips:
            ex ^= 1 << f
        dv, fv = decode(lay, ex)
        flag_text = ", ".join(f"{n} = {v}" for n, v in zip([f1, f2], fv, strict=False))
        behave = (
            f"`{c}` is a received {name} codeword, possibly corrupted. {syn}{rule}\n\n"
            f"Example: {c} = {width}'b{ex:0{width}b} gives {d} = {k}'b{dv:0{k}b}, {flag_text}."
        )
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("comb", inputs, outputs)
        + "\n\n"
        + surface.choice(INTRO).format(code=name, thing="encoder" if p["op"] == "encode" else "decoder")
        + "\n"
        + _layout_text(lay, c, d)
        + "\n\n"
        + behave
        + "\n"
    )

    if p["op"] == "encode":

        def vec(v):
            return ({d: v}, {c: encode(lay, v)})

        if k <= 10:
            vectors, big = [vec(v) for v in range(1 << k)], None
            stimulus.shuffle(vectors)
        else:
            corners = [0, mask(k)] + [1 << i for i in range(k)] + [mask(k) ^ (1 << i) for i in range(k)]
            vectors = [vec(v) for v in corners] + [vec(stimulus.getrandbits(k)) for _ in range(700)]
            big = [vec(stimulus.getrandbits(k)) for _ in range(4000)]
    else:

        def vec(v):
            dv, fv = decode(lay, v)
            return ({c: v}, {d: dv, **dict(zip([f1, f2], fv, strict=False))})

        def errors(words):
            # Every codeword unchanged and with each single-bit error.
            out = []
            for dv in words:
                cw = encode(lay, dv)
                out += [vec(cw)] + [vec(cw ^ (1 << i)) for i in range(width)]
            return out

        if width <= 10:
            vectors, big = [vec(v) for v in range(1 << width)], None
            stimulus.shuffle(vectors)
        else:
            # As many codewords as fit the check budget beside 200 random words: 50 for 15 bits, 28 for 31.
            count = min(50, (MAX_CHECKS - 200) // (width + 1))
            words = [0, mask(k)] + [stimulus.getrandbits(k) for _ in range(count - 2)]
            vectors = errors(words) + [vec(stimulus.getrandbits(width)) for _ in range(200)]
            stimulus.shuffle(vectors)
            big = errors([stimulus.getrandbits(k) for _ in range(250)])
    return Item(
        family=NAME,
        params=p,
        kind="comb",
        module=module,
        inputs=inputs,
        outputs=outputs,
        vectors=vectors,
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=big,
    )
