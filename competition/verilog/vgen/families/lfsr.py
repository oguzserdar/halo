"""N-bit linear-feedback shift register, Fibonacci or Galois form, with enable, synchronous reset to a seed and an
optional parallel load."""

from vgen.items import STATE_OUTPUTS, Item, identity, mask, port_lines, spec_ports

NAME = "lfsr"
HELDOUT = False
REGIONS = {"train": range(4, 11), "eval": range(11, 17)}


def _out_bit(n, direction):
    """The bit that leaves the register on a shift."""
    return n - 1 if direction == "left" else 0


def _tap_range(n, form, direction):
    """Bit indices a tap may use besides the outgoing bit (Fibonacci) or at all (Galois)."""
    if form == "fibonacci":
        return list(range(0, n - 1)) if direction == "left" else list(range(1, n))
    return list(range(1, n)) if direction == "left" else list(range(0, n - 1))


def draw(rng, region):
    n = rng.choice(REGIONS[region])
    form = rng.choice(["fibonacci", "galois"])
    direction = rng.choice(["left", "right"])
    pool = _tap_range(n, form, direction)
    taps = rng.sample(pool, rng.randint(1, min(3, len(pool) - 1)))  # leave a free index for tap_shift
    if form == "fibonacci":
        taps.append(_out_bit(n, direction))
    return {
        "n": n,
        "form": form,
        "dir": direction,
        "taps": sorted(taps),
        "seed": rng.randrange(1, 1 << n),
        "load": rng.choice([False, True]),
        "reset_low": rng.choice([False, True]),
    }


def validate(p, region):
    """Raise ValueError unless ``p`` is a draw() for ``region``: exact fields and types, sorted distinct taps from the
    tap range (plus the outgoing bit for Fibonacci), a nonzero seed below 2**n."""
    fields = {"n", "form", "dir", "taps", "seed", "load", "reset_low"}
    n = p.get("n")
    if set(p) != fields or type(n) is not int or n not in REGIONS[region] or p["form"] not in ("fibonacci", "galois") \
            or p["dir"] not in ("left", "right") or type(p["load"]) is not bool or type(p["reset_low"]) is not bool:
        raise ValueError(f"lfsr: {p} is not a {region}-region draw")
    pool = _tap_range(n, p["form"], p["dir"])
    taps = p["taps"]
    free = [t for t in taps if not (p["form"] == "fibonacci" and t == _out_bit(n, p["dir"]))]
    ok = (
        type(taps) is list and all(type(t) is int for t in taps) and taps == sorted(set(taps))
        and len(free) == len(taps) - (p["form"] == "fibonacci")
        and set(free) <= set(pool) and 1 <= len(free) <= min(3, len(pool) - 1)
        and type(p["seed"]) is int and 0 < p["seed"] < 1 << n
    )
    if not ok:
        raise ValueError(f"lfsr: taps {taps!r} or seed {p['seed']!r} not a draw for n = {n}")


def _next(n, form, direction, taps, s):
    o = (s >> _out_bit(n, direction)) & 1
    if form == "fibonacci":
        fb = 0
        for t in taps:
            fb ^= (s >> t) & 1
        return ((s << 1) & mask(n)) | fb if direction == "left" else (s >> 1) | (fb << (n - 1))
    m = sum(1 << t for t in taps)
    rot = ((s << 1) & mask(n)) | o if direction == "left" else (s >> 1) | (o << (n - 1))
    return rot ^ (m if o else 0)


def golden_run(p, plan):
    """plan: [dict(rst, en, load, d)] with rst as 'active' (1 = reset) -> [state after each edge]."""
    s, out = 0, []
    for c in plan:
        if c["rst"]:
            s = p["seed"]
        elif c["load"]:
            s = c["d"]
        elif c["en"]:
            s = _next(p["n"], p["form"], p["dir"], p["taps"], s)
        out.append(s)
    return out


def _extras(p):
    o = _out_bit(p["n"], p["dir"])
    return [t for t in p["taps"] if not (p["form"] == "fibonacci" and t == o)]


def _shifted_taps(p):
    """Move the highest optional tap to the nearest free index allowed for it."""
    extras, pool = _extras(p), _tap_range(p["n"], p["form"], p["dir"])
    t = max(extras)
    free = sorted((c for c in pool if c not in p["taps"]), key=lambda c: (abs(c - t), c))
    return sorted([x for x in p["taps"] if x != t] + [free[0]])


def rtl(p, module, ports, bug=None):
    n, form = p["n"], p["form"]
    rst, en, ld, d, q = ports
    direction = p["dir"]
    if bug == "dir_flip":
        direction = "right" if direction == "left" else "left"
    taps = p["taps"]
    if bug == "tap_drop":
        taps = [t for t in taps if t != min(_extras(p))]
    if bug == "tap_shift":
        taps = _shifted_taps(p)
    o = f"{q}[{_out_bit(n, direction)}]"
    if form == "fibonacci":
        fb = " ^ ".join(f"{q}[{t}]" for t in taps)
        if bug == "xnor":
            fb = f"!({fb})"
        nxt = f"{{{q}[{n - 2}:0], fb}}" if direction == "left" else f"{{fb, {q}[{n - 1}:1]}}"
        decl = f"  wire fb = {fb};\n"
    else:
        m = sum(1 << t for t in taps)
        cond = f"!{o}" if bug == "xnor" else o
        rot = f"{{{q}[{n - 2}:0], {o}}}" if direction == "left" else f"{{{o}, {q}[{n - 1}:1]}}"
        nxt = f"{rot} ^ ({{{n}{{{cond}}}}} & {n}'b{m:0{n}b})"
        decl = ""
    seed = p["seed"]
    if bug == "seed_wrong":
        seed = 1 if seed != 1 else mask(n)
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    step = "" if bug == "enable_ignored" else f"if ({en}) "
    if p["load"]:
        ld_cond = f"{ld} && {en}" if bug == "load_needs_en" else ld
        body = (
            f"    if ({active}) {q} <= {n}'d{seed};\n"
            f"    else if ({ld_cond}) {q} <= {d};\n"
            f"    else {step}{q} <= {nxt};\n"
        )
    elif bug == "reset_needs_en":
        body = f"    if ({en}) begin\n      if ({active}) {q} <= {n}'d{seed};\n      else {q} <= {nxt};\n    end\n"
    else:
        body = f"    if ({active}) {q} <= {n}'d{seed};\n    else {step}{q} <= {nxt};\n"
    ins = [(rst, 1), (en, 1)] + ([(ld, 1), (d, n)] if p["load"] else [])
    return (
        f"module {module} (\n{port_lines('seq', ins, [(q, n)], reg_outputs=True)}\n);\n{decl}"
        f"  always @(posedge clk) begin\n{body}  end\nendmodule\n"
    )


def bugs(p):
    return [
        "tap_drop",
        "tap_shift",
        "dir_flip",
        "xnor",
        "enable_ignored",
        "seed_wrong",
        "reset_polarity",
        "load_needs_en" if p["load"] else "reset_needs_en",
    ]


def _bits(xs):
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _rule(p, q):
    n, direction = p["n"], p["dir"]
    o = _out_bit(n, direction)
    if direction == "left":
        move = f"every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit {n - 1} leaves"
        enter = "bit 0"
    else:
        move = "every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves"
        enter = f"bit {n - 1}"
    if p["form"] == "fibonacci":
        return (
            f"Fibonacci form, shifting {direction}: on an advancing edge {move}, and {enter} receives the feedback "
            f"bit, the XOR of the current (pre-shift) bits {_bits(p['taps'])} of `{q}`."
        )
    m = sum(1 << t for t in p["taps"])
    return (
        f"Galois form, shifting {direction}: on an advancing edge {move} and re-enters at {enter}; in addition, when "
        f"that outgoing bit (the old bit {o}) is 1, bits {_bits(p['taps'])} of the shifted value are inverted. "
        f"Equivalently, next = shifted ^ ({n}'b{m:0{n}b} if the old bit {o} is 1, else 0)."
    )


PHRASES = (
    "Behaviour: a {n}-bit linear-feedback shift register whose state is the output `{q}`. All changes happen on the "
    "rising edge of `clk`. {rst_s} {load_s}Otherwise, when `{en}` is 1 the register advances one step, and when `{en}` "
    "is 0 it holds its value. {rule}\n\nExample: {ex}",
    "Implement an LFSR of {n} bits, registered on the rising edge of `clk`, with the current state driven on `{q}`. "
    "Priority on each edge: {prio}. {rst_s} {load_s}An advance happens only on edges where `{en}` is 1.\n\nStep rule. "
    "{rule}\n\nWorked example: {ex}",
    "Sequential circuit (rising edge of `clk`, all controls synchronous). `{q}` is a {n}-bit register used as a "
    "linear-feedback shift register. {rule} {rst_s} {load_s}When `{en}` is 0 (and no {other} is active), `{q}` keeps "
    "its value.\n\n{ex}",
)


def _plan(p, rng, cycles):
    n = p["n"]
    plan = [{"rst": 1, "en": rng.getrandbits(1), "load": 0, "d": 0} for _ in range(2)]
    en = 1
    while len(plan) < cycles:
        if rng.random() < 0.12:
            en = int(rng.random() < 0.7)
        r = rng.random()
        c = {"rst": 0, "en": en, "load": 0, "d": rng.getrandbits(n) if p["load"] else 0}
        if r < 0.03:
            c["rst"], c["en"] = 1, rng.getrandbits(1)
        elif p["load"] and r < 0.09:
            c["load"], c["en"] = 1, rng.getrandbits(1)
            if rng.random() < 0.15:
                c["d"] = rng.choice([0, mask(n), 1 << (n - 1), 1])
        plan.append(c)
    return plan[:cycles]


def build(p, surface, stimulus, module_name):
    n = p["n"]
    ports = list(
        surface.choice(
            [
                ("rst", "en", "load", "din", "q"),
                ("reset", "enable", "ld", "data", "state"),
                ("clr", "ce", "wr", "d", "value"),
                ("srst", "step", "set", "init", "out"),
            ]
        )
    )
    if p["reset_low"]:
        ports[0] += "_n"
    rst, en, ld, d, q = ports
    module = module_name(surface, identity(NAME, p))
    lvl = "low" if p["reset_low"] else "high"
    rst_s = (
        f"`{rst}` is a synchronous reset, active {lvl}: on an edge where it is active, `{q}` becomes {n}'d{p['seed']}."
    )
    if p["load"]:
        load_s = f"Else, when `{ld}` is 1, `{q}` is loaded with `{d}` (regardless of `{en}`). "
        prio = f"reset, then load (`{ld}`), then advance (`{en}`)"
        other = "reset or load"
    else:
        load_s, prio, other = "", f"reset, then advance (`{en}`)", "reset"
    states, s = [], p["seed"]
    for _ in range(3):
        s = _next(n, p["form"], p["dir"], p["taps"], s)
        states.append(s)
    ex = (
        f"After a reset `{q}` = {n}'b{p['seed']:0{n}b}; three advancing edges then give "
        + ", ".join(f"{n}'b{v:0{n}b}" for v in states)
        + "."
    )
    ins = [(rst, 1), (en, 1)] + ([(ld, 1), (d, n)] if p["load"] else [])
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", ins, [(q, n)])
        + "\n\n"
        + surface.choice(PHRASES).format(
            n=n, q=q, en=en, rst_s=rst_s, load_s=load_s, prio=prio, other=other, rule=_rule(p, q), ex=ex
        )
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    on = 0 if p["reset_low"] else 1

    def cycles(k):
        plan = _plan(p, stimulus, k)
        outs = golden_run(p, plan)
        vecs = []
        for c, s in zip(plan, outs, strict=True):
            iv = {rst: c["rst"] if on else 1 - c["rst"], en: c["en"]}
            if p["load"]:
                iv.update({ld: c["load"], d: c["d"]})
            vecs.append((iv, {q: s}))
        return vecs

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(ins[0][0], on, "sync"),
        module=module,
        inputs=ins,
        outputs=[(q, n)],
        vectors=cycles(360),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=cycles(3000),
        moore=True,
    )
