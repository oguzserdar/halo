"""Serial pattern detector: a registered `hit` when the last L bits received since reset match a pattern.

Held out: never generated for training (the hand-written seq_detect1011 is in the held-out split too).
"""

from vgen.items import STATE_OUTPUTS, Item, identity

NAME = "seqdetect"
HELDOUT = True
LENGTHS = range(3, 8)


def has_border(pattern: str) -> bool:
    """True if a proper suffix of the pattern equals its prefix, the only case where overlapping matches can occur."""
    length = len(pattern)
    return any(pattern[s:] == pattern[: length - s] for s in range(1, length))


def draw(rng, region):
    length = rng.choice(LENGTHS)
    pattern = "".join(rng.choice("01") for _ in range(length))
    overlap = rng.choice([False, True])
    return {
        "pattern": pattern,
        # Canonical: without a border both modes behave identically, so the pair must share one identity.
        "overlap": overlap and has_border(pattern),
        "reset_low": rng.choice([False, True]),
    }


def golden_run(p, plan):
    """plan: [(reset_active, bit)] -> [hit] after each clock edge."""
    pat, length = [int(c) for c in p["pattern"]], len(p["pattern"])
    hist, hit, out = [], 0, []
    for reset, bit in plan:
        if reset:
            hist, hit = [], 0
        else:
            window = hist + [bit]
            hit = int(len(window) >= length and window[-length:] == pat)
            hist = [] if hit and not p["overlap"] else window[-(length - 1) :]
        out.append(hit)
    return out


def rtl(p, module, ports, bug=None):
    rst, x, hit = ports
    pattern, length = p["pattern"], len(p["pattern"])
    if bug == "pat_msb":
        pattern = ("1" if pattern[0] == "0" else "0") + pattern[1:]
    if bug == "pat_lsb":
        pattern = pattern[:-1] + ("1" if pattern[-1] == "0" else "0")
    overlap = p["overlap"] != (bug == "overlap_flip")
    cw = (length - 1).bit_length()
    active = f"!{rst}" if p["reset_low"] != (bug == "reset_polarity") else rst
    window = f"{{h, {x}}} == {length}'b{pattern}"
    if bug == "short_window":
        window = f"{{h[{length - 3}:0], {x}}} == {length - 1}'b{pattern[1:]}"
    full = "1'b1" if bug == "no_fill_gate" else f"(cnt == {cw}'d{length - 1})"
    clear = "" if bug == "reset_keeps_history" else f" h <= {length - 1}'d0; cnt <= {cw}'d0;"
    restart = (
        f"      if (m) begin h <= {length - 1}'d0; cnt <= {cw}'d0; end\n      else begin\n"
        if not overlap
        else "      begin\n"
    )
    shift = f"{{h[{length - 3}:0], {x}}}"
    late = bug == "late"
    regs = "  reg m_d;\n" if late else ""
    hit_set = f"m_d <= m; {hit} <= m_d;" if late else f"{hit} <= m;"
    hit_clr = f"{hit} <= 1'b0;" + (" m_d <= 1'b0;" if late else "")
    return (
        f"module {module} (\n    input clk,\n    input {rst},\n    input {x},\n    output reg {hit}\n);\n"
        f"  reg [{length - 2}:0] h;\n  reg [{cw - 1}:0] cnt;\n{regs}"
        f"  wire m = {full} && ({window});\n"
        f"  always @(posedge clk) begin\n"
        f"    if ({active}) begin{clear} {hit_clr} end\n"
        f"    else begin\n      {hit_set}\n{restart}"
        f"        h <= {shift};\n        if (cnt != {cw}'d{length - 1}) cnt <= cnt + 1'b1;\n      end\n"
        f"    end\n  end\nendmodule\n"
    )


BUGS = (
    "pat_msb",
    "pat_lsb",
    "overlap_flip",
    "reset_polarity",
    "short_window",
    "no_fill_gate",
    "reset_keeps_history",
    "late",
)

PHRASES = (
    "Behaviour: `{x}` carries one bit per rising edge of `clk`. On each rising edge, `{hit}` is updated to 1 if the "
    "last {L} eligible bits (including the one sampled on this edge, oldest first) are {pat}, and to 0 otherwise. "
    "{ov} `{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active, `{hit}` becomes 0 and "
    "every bit received before is forgotten.",
    "Build a detector for the serial bit pattern {pat} ({L} bits, first-received bit on the left). The input `{x}` is "
    "sampled on every rising edge of `clk`; the registered output `{hit}` is 1 for one clock after an edge at which the "
    "last {L} eligible bits spell the pattern, and 0 otherwise. {ov} Reset `{rst}` is synchronous and active {lvl}; it "
    "clears `{hit}`, and bits received before it are never eligible.",
    "Sequential circuit, rising edge of `clk`. Watch the stream on `{x}` and flag the pattern {pat}: after each edge, "
    "`{hit}` holds 1 if and only if the {L} most recent eligible input bits, read oldest to newest, spell {pat}. {ov} "
    "`{rst}` (synchronous, active {lvl}) clears the output and makes every earlier bit ineligible.",
)
OVERLAP = (
    "Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the "
    "next.",
    "Only bits received after the last reset and after the last match are eligible: once a match is reported, the "
    "bits that formed it are discarded, so matches never overlap.",
)


def _example(p) -> str:
    """A trace from reset whose second match is one the overlap rule decides, when the pattern can overlap itself."""
    pat, length = p["pattern"], len(p["pattern"])
    shifts = [s for s in range(1, length) if pat[s:] == pat[: length - s]]
    bits = pat + (pat[length - shifts[0] :] if shifts else pat) + pat
    hits = golden_run(p, [(0, int(b)) for b in bits])
    return (
        f"Example, starting right after a reset edge: input bits {' '.join(bits)} on successive edges give the output "
        f"{' '.join(map(str, hits))} after each of those edges."
    )


def _plan(p, rng, cycles, reset_on):
    pat, length = [int(c) for c in p["pattern"]], len(p["pattern"])
    # Shifts at which the pattern overlaps itself; appending pat[length - s:] makes a second match s bits later.
    shifts = [s for s in range(1, length) if pat[s:] == pat[: length - s]]
    plan = [(1, 0), (1, 1)]
    while len(plan) < cycles:
        r = rng.random()
        if r < 0.25:
            plan += [(0, b) for b in pat]
        elif r < 0.4 and shifts:
            plan += [(0, b) for b in pat + pat[length - rng.choice(shifts) :]]
        elif r < 0.5:
            near = pat[:]
            near[rng.choice([0, rng.randrange(length)])] ^= 1  # a near miss, often in the oldest bit
            plan += [(0, b) for b in near]
        elif r < 0.55:
            # A reset, then only the tail of the pattern: a match here would come from pre-reset or never-received bits.
            # Cutting at most the leading zeros makes the tail look like a full match against cleared history.
            lead = next((i for i, b in enumerate(pat) if b), length - 1)
            cut = rng.randrange(1, lead + 1) if lead else rng.randrange(1, length)
            plan += [(1, rng.getrandbits(1))] + [(0, b) for b in pat[cut:]]
        elif r < 0.6:
            plan += [(0, b) for b in pat[: rng.randrange(1, length)]]
            plan.append((1, rng.getrandbits(1)))
        else:
            plan.append((0, rng.getrandbits(1)))
        if rng.random() < 0.02:
            plan.append((1, rng.getrandbits(1)))
    return [(reset, bit, reset_on if reset else 1 - reset_on) for reset, bit in plan[:cycles]]


def build(p, surface, stimulus, module_name):
    ports = surface.choice([("rst", "x", "hit"), ("reset", "din", "found"), ("clr", "bit_in", "match")])
    rst, x, hit = ports
    if p["reset_low"]:
        rst = rst + "_n"
        ports = (rst, x, hit)
    module = module_name(surface, identity(NAME, p))
    spec = (
        f"Write a synthesizable Verilog module named `{module}`.\n\nPorts:\n- input        clk\n"
        f"- input        {rst}\n- input        {x}\n- output       {hit}\n\n"
        + surface.choice(PHRASES).format(
            x=x,
            hit=hit,
            rst=rst,
            L=len(p["pattern"]),
            pat=p["pattern"],
            lvl="low" if p["reset_low"] else "high",
            ov=OVERLAP[0] if p["overlap"] else OVERLAP[1],
        )
        + " "
        + _example(p)
        + "\n\n"
        + STATE_OUTPUTS
        + "\n"
    )
    reset_on = 0 if p["reset_low"] else 1

    def cycles(n):
        plan = _plan(p, stimulus, n, reset_on)
        hits = golden_run(p, [(reset, bit) for reset, bit, _ in plan])
        return [({rst: level, x: bit}, {hit: h}) for (_, bit, level), h in zip(plan, hits, strict=True)]

    return Item(
        family=NAME,
        params=p,
        kind="seq",
        reset=(rst, reset_on, "sync"),
        module=module,
        inputs=[(rst, 1), (x, 1)],
        outputs=[(hit, 1)],
        vectors=cycles(320),
        spec=spec,
        ref=rtl(p, module, ports),
        mutants={b: rtl(p, module, ports, b) for b in BUGS},
        big_vectors=cycles(3000),
        moore=True,
    )
