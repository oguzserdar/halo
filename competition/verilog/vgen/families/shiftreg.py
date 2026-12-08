"""W-bit shift register: serial-in parallel-out with enable, or parallel-load serial-out with load/shift control."""

from vgen.items import STATE_OUTPUTS, Item, identity, mask, spec_ports

NAME = "shiftreg"
HELDOUT = False
REGIONS = {"train": range(3, 9), "eval": range(9, 17)}
# The one parameter that sets the port widths, and every value the generator builds; nothing else depends on it.
COMMON_WIDTH = ("w", range(3, 17))


def draw(rng, region):
    return {
        "w": rng.choice(REGIONS[region]),
        "mode": rng.choice(["sipo", "piso"]),
        "dir": rng.choice(["left", "right"]),
        "reset_low": rng.choice([False, True]),
    }


def _shift(w, direction, q, fill):
    return ((q << 1) & mask(w)) | fill if direction == "left" else (q >> 1) | (fill << (w - 1))


def _step(p, q, c):
    """One rising edge. c: dict(rst, en, sin, load, d) with rst as 'active'."""
    if c["rst"]:
        return 0
    if p["mode"] == "piso" and c["load"]:
        return c["d"]
    if c["en"]:
        return _shift(p["w"], p["dir"], q, c["sin"] if p["mode"] == "sipo" else 0)
    return q


def _out(p, q):
    if p["mode"] == "sipo":
        return q
    return (q >> (p["w"] - 1)) & 1 if p["dir"] == "left" else q & 1


def rtl(p, module, ports, bug=None):
    w, sipo = p["w"], p["mode"] == "sipo"
    direction = p["dir"]
    if bug == "dir_flip":
        direction = "right" if direction == "left" else "left"
    active = f"!{ports[0]}" if p["reset_low"] != (bug == "reset_polarity") else ports[0]
    start = f"{w}'d0"
    if bug == "reset_value":
        start = f"{w}'d1" if sipo else f"{{{w}{{1'b1}}}}"
    if sipo:
        rst, en, sin, q = ports
        r = q
        fill = f"!{sin}" if bug == "sin_inverted" else sin
    else:
        rst, ld, en, d, sout = ports
        r = "r"
        fill = "1'b1" if bug == "fill_one" else "1'b0"
    if direction == "left":
        nxt = f"{{{r}[{w - 2}:0], {fill}}}"
        if bug == "wrong_slice":
            nxt = f"{{{r}[{w - 1}:1], {fill}}}"
        if bug == "stuck_end":
            nxt = f"{{{r}[{w - 1}], {r}[{w - 3}:0], {fill}}}"
    else:
        nxt = f"{{{fill}, {r}[{w - 1}:1]}}"
        if bug == "wrong_slice":
            nxt = f"{{{fill}, {r}[{w - 2}:0]}}"
        if bug == "stuck_end":
            nxt = f"{{{fill}, {r}[{w - 1}:2], {r}[0]}}"
    shift = f"{r} <= {nxt};" if bug == "enable_ignored" else f"if ({en}) {r} <= {nxt};"
    if sipo:
        if bug == "reset_needs_en":
            body = f"    if ({en}) begin\n      if ({active}) {r} <= {start};\n      else {r} <= {nxt};\n    end\n"
        else:
            body = f"    if ({active}) {r} <= {start};\n    else {shift}\n"
        return (
            f"module {module} (\n    input clk,\n    input {rst},\n    input {en},\n    input {sin},\n"
            f"    output reg [{w - 1}:0] {q}\n);\n  always @(posedge clk) begin\n{body}  end\nendmodule\n"
        )
    load_cond = f"{ld} && {en}" if bug == "load_needs_en" else ld
    if bug == "load_priority":
        body = f"    if ({active}) {r} <= {start};\n    else if ({en}) {r} <= {nxt};\n    else if ({ld}) {r} <= {d};\n"
    else:
        body = f"    if ({active}) {r} <= {start};\n    else if ({load_cond}) {r} <= {d};\n    else {shift}\n"
    left = (p["dir"] == "left") != (bug == "sout_wrong_end")
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {ld},\n    input {en},\n"
        f"    input [{w - 1}:0] {d},\n    output {sout}\n);\n  reg [{w - 1}:0] r;\n"
        f"  always @(posedge clk) begin\n{body}  end\n  assign {sout} = r[{w - 1 if left else 0}];\nendmodule\n"
    )


def bugs(p):
    common = ["dir_flip", "enable_ignored", "reset_polarity", "reset_value"]
    if p["mode"] == "sipo":
        return common + ["wrong_slice", "stuck_end", "sin_inverted", "reset_needs_en"]
    return common + ["sout_wrong_end", "load_needs_en", "load_priority", "fill_one"]


def _move(w, direction):
    if direction == "left":
        return f"every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit {w - 1} is lost)"
    return "every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost)"


PHRASES = {
    "sipo": (
        "Behaviour: a {w}-bit serial-in, parallel-out shift register; its contents are the output `{q}`. {rst_s} "
        "Otherwise, on a rising edge of `clk` where `{en}` is 1, {move} and bit {entry} takes `{sin}`; when `{en}` is "
        "0 the register holds.\n\nExample: {ex}",
        "Implement a shift register of {w} bits that shifts {dir} and shows all its bits in parallel on `{q}`. On each "
        "rising edge of `clk` with `{en}` = 1, {move}, and the serial input `{sin}` enters at bit {entry}. With `{en}` "
        "= 0 nothing changes. {rst_s}\n\nWorked example: {ex}",
        "Sequential circuit (rising edge of `clk`, synchronous controls). `{q}` is a {w}-bit register fed serially "
        "from `{sin}` at bit {entry}: when `{en}` is 1, {move}. {rst_s}\n\n{ex}",
    ),
    "piso": (
        "Behaviour: a {w}-bit parallel-load, serial-out shift register, updated on the rising edge of `clk`. {rst_s} "
        "Else, when `{ld}` is 1 the register is loaded with `{d}` (whatever `{en}` is). Else, when `{en}` is 1 the "
        "register shifts {dir}: {move}, and bit {entry} becomes 0. Otherwise it holds. The serial output `{sout}` is "
        "always the register's bit {tap}.\n\nExample: {ex}",
        "Implement a parallel-to-serial converter of {w} bits. On each rising edge of `clk`, in priority order: reset "
        "({rst_word}), load (`{ld}` = 1 copies `{d}` into the register), shift (`{en}` = 1: {move}, with 0 entering "
        "at bit {entry}), else hold. {rst_s} `{sout}` shows bit {tap} of the register (the next bit to be shifted "
        "out), so after a load it carries `{d}[{tap}]` first.\n\nWorked example: {ex}",
        "Sequential circuit, rising edge of `clk`, synchronous controls. A {w}-bit internal register is loaded from "
        "`{d}` when `{ld}` is 1 and otherwise, when `{en}` is 1, shifted {dir} ({move}; a 0 enters at bit {entry}); "
        "a load takes precedence over a shift, and with neither the register holds. `{sout}` = register bit {tap}. "
        "{rst_s}\n\n{ex}",
    ),
}


def _plan(p, rng, cycles):
    w = p["w"]
    plan = [{"rst": 1, "en": rng.getrandbits(1), "sin": rng.getrandbits(1), "load": 0, "d": 0} for _ in range(2)]
    en = 1
    while len(plan) < cycles:
        if rng.random() < 0.12:
            en = int(rng.random() < 0.75)
        c = {"rst": 0, "en": en, "sin": rng.getrandbits(1), "load": 0, "d": 0}
        if p["mode"] == "piso":
            c["d"] = rng.getrandbits(w)
        r = rng.random()
        if r < 0.03:
            c["rst"], c["en"] = 1, rng.getrandbits(1)
        elif p["mode"] == "piso" and r < 0.12:
            c["load"], c["en"] = 1, rng.getrandbits(1)
        plan.append(c)
    return plan[:cycles]


def build(p, surface, stimulus, module_name):
    w, sipo = p["w"], p["mode"] == "sipo"
    if sipo:
        choices = [
            ("rst", "en", "din", "q"),
            ("reset", "shift", "sin", "data"),
            ("clr", "ce", "ser_in", "par_out"),
            ("srst", "enable", "bit_in", "word"),
        ]
    else:
        choices = [
            ("rst", "load", "en", "d", "sout"),
            ("reset", "ld", "shift", "data", "ser_out"),
            ("clr", "wr", "ce", "par_in", "q"),
            ("srst", "capture", "step", "word", "bit_out"),
        ]
    ports = list(surface.choice(choices))
    if p["reset_low"]:
        ports[0] += "_n"
    module = module_name(surface, identity(NAME, p))
    lvl = "low" if p["reset_low"] else "high"
    entry = 0 if p["dir"] == "left" else w - 1
    tap = w - 1 if p["dir"] == "left" else 0
    if sipo:
        rst, en, sin, q = ports
        ins, outs = [(rst, 1), (en, 1), (sin, 1)], [(q, w)]
        rst_s = f"`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active, `{q}` becomes 0."
        bits = [stimulus.getrandbits(1) for _ in range(3)]
        steps = [{"rst": 1, "en": 1, "sin": 0, "load": 0, "d": 0}] + [
            {"rst": 0, "en": 1, "sin": b, "load": 0, "d": 0} for b in bits
        ]
        vals, s = [], 0
        for c in steps:
            s = _step(p, s, c)
            vals.append(s)
        ex = (
            f"After a reset `{q}` = {w}'b{0:0{w}b}; three edges with `{en}` = 1 and `{sin}` = "
            + ", ".join(str(b) for b in bits)
            + " give `"
            + q
            + "` = "
            + ", ".join(f"{w}'b{v:0{w}b}" for v in vals[1:])
            + "."
        )
        fmt = {"q": q, "en": en, "sin": sin}
    else:
        rst, ld, en, d, sout = ports
        ins, outs = [(rst, 1), (ld, 1), (en, 1), (d, w)], [(sout, 1)]
        rst_s = (
            f"`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active the register becomes 0 "
            f"(so `{sout}` becomes 0)."
        )
        ed = stimulus.getrandbits(w) | 1 << tap
        s = _step(p, 0, {"rst": 0, "en": 0, "sin": 0, "load": 1, "d": ed})
        seq = [_out(p, s)]
        for _ in range(w):
            s = _step(p, s, {"rst": 0, "en": 1, "sin": 0, "load": 0, "d": 0})
            seq.append(_out(p, s))
        ex = (
            f"An edge with `{ld}` = 1 and `{d}` = {w}'b{ed:0{w}b} makes `{sout}` = {seq[0]}; the next {w} edges with "
            f"`{ld}` = 0 and `{en}` = 1 make `{sout}` = " + ", ".join(str(b) for b in seq[1:]) + "."
        )
        fmt = {"ld": ld, "en": en, "d": d, "sout": sout, "rst_word": f"`{rst}` active {lvl}"}
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n"
        + spec_ports("seq", ins, outs)
        + "\n\n"
        + surface.choice(PHRASES[p["mode"]]).format(
            w=w, dir=p["dir"], move=_move(w, p["dir"]), entry=entry, tap=tap, rst_s=rst_s, ex=ex, **fmt
        )
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    on = 0 if p["reset_low"] else 1

    def cycles(k):
        vecs, s = [], 0
        for c in _plan(p, stimulus, k):
            s = _step(p, s, c)
            iv = {ports[0]: on if c["rst"] else 1 - on, en: c["en"]}
            iv.update({sin: c["sin"]} if sipo else {ld: c["load"], d: c["d"]})
            vecs.append((iv, {outs[0][0]: _out(p, s)}))
        return vecs

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(ins[0][0], on, "sync"),
        module=module,
        inputs=ins,
        outputs=outs,
        vectors=cycles(360),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in bugs(p)},
        big_vectors=cycles(3000),
        moore=True,
    )
