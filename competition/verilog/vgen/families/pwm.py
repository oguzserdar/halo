"""PWM generator: a free-running period counter and a registered output that is active while the count is within the
duty input (left-aligned) or within the last duty counts of the period (right-aligned).

A control-logic training family (operations.json, operation pwm_generation). The machine (the count and the output)
is built from the parameters (vgen/ctrl.py); the spec describes the waveform in words, never a state table. Every
shape keeps the machine within the bench budget: (duty width, period) 2/3, 2/4, 3/5, 3/6 or 3/8 in the train region,
3/7 in the eval region.
"""

from vgen import ctrl

NAME = "pwm"
HELDOUT = False
SHAPES = {"train": [(2, 3), (2, 4), (3, 5), (3, 6), (3, 8)], "eval": [(3, 7)]}  # (duty width, period)


def draw(rng, region):
    w, period = rng.choice(SHAPES[region])
    return {
        "w": w,
        "period": period,
        "align": rng.choice(["left", "right"]),
        "active_low": rng.choice([False, True]),
        "enable": rng.choice([False, True]),
        "show_count": rng.choice([False, True]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """Periods 7 and 8 with an enable need a bench past MAX_CHECKS to catch every table substitution: refused."""
    return not (p["period"] >= 7 and p["enable"])


def _active(p, c, duty):
    on = c < duty if p["align"] == "left" else c >= p["period"] - duty
    return int(on != p["active_low"])


def _cw(p):
    return (p["period"] - 1).bit_length()


def machine(p):
    """State (count, output level). Input word {duty, en} with en only when the family has an enable."""
    period, en_bit = p["period"], int(p["enable"])

    def step(s, a):
        c, o = s
        if en_bit and not a & 1:
            return s
        c = (c + 1) % period
        return (c, _active(p, c, a >> en_bit))

    def out(s):
        return (s[0] << 1 | s[1]) if p["show_count"] else s[1]

    return ctrl.minimal(ctrl.machine([(0, int(p["active_low"]))], step, out, p["w"] + en_bit))


ALIGN = {
    "left": "active for the cycle after that edge exactly when the new count is less than `{d}` (so a period starts "
    "with `{d}` active cycles)",
    "right": "active for the cycle after that edge exactly when the new count is at least {period} minus `{d}` (so "
    "a period ends with `{d}` active cycles)",
}
PHRASES = (
    "Behaviour: a pulse-width modulator, sequential on the rising edge of `clk`. An internal counter runs through "
    "0, 1, ..., {top} and wraps back to 0, so one period is {period} cycles. {adv} the counter takes its next value "
    "and the output `{o}` becomes {align}. `{d}` is the duty value, read at every such edge.{big} {level} {en_s}"
    "{cnt}`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active the counter becomes 0 "
    "and `{o}` inactive.",
    "Sequential circuit (rising edge of `clk`, synchronous controls): a PWM output with a period of {period} cycles "
    "and a {w}-bit duty input `{d}`. A counter steps 0 to {top} and wraps. {adv} the counter advances and `{o}` is "
    "updated: it is {align}.{big} {level} {en_s}{cnt}Reset `{rst}` (synchronous, active {lvl}) clears the counter "
    "and makes `{o}` inactive.",
)


def build(p, surface, stimulus, module_name):
    w, period = p["w"], p["period"]
    d, en, o, cnt = surface.choice([("duty", "en", "pwm_out", "count"), ("level", "enable", "out", "phase"),
                                    ("dc", "ce", "q", "cnt"), ("duty_i", "en_i", "pwm_o", "count_o")])
    outs = ([(cnt, _cw(p))] if p["show_count"] else []) + [(o, 1)]
    ins = [(d, w)] + ([(en, 1)] if p["enable"] else [])
    fsm = machine(p)
    duty = min(period - 1, 2)
    ex_in = [duty] * (period + 2) + [period - 1] * 3
    s, ex_out = 0, []
    for v in ex_in:
        s = fsm["next"][s][v << 1 | 1 if p["enable"] else v]
        ex_out.append(fsm["out"][s])

    def show(word):
        return f"({word >> 1}, {word & 1})" if p["show_count"] else str(word)

    level = ("Active means `{o}` = 0 (the output is active low); inactive is 1." if p["active_low"] else
             "Active means `{o}` = 1; inactive is 0.").format(o=o)
    big = (f" A duty value of {period} or more keeps `{o}` active for the whole period." if (1 << w) - 1 >= period
           else "")

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            top=period - 1, period=period, w=w, d=d, o=o, rst=rst, lvl=lvl, level=level, big=big,
            align=ALIGN[p["align"]].format(d=d, period=period),
            adv=f"At each rising edge where `{en}` is 1," if p["enable"] else "At each rising edge",
            en_s=(f"At an edge where `{en}` is 0 the counter and `{o}` hold their values. " if p["enable"] else ""),
            cnt=f"`{cnt}` shows the counter. " if p["show_count"] else "",
        )
        shown = f"(`{cnt}`, `{o}`)" if p["show_count"] else f"`{o}`"
        held = f" with `{en}` = 1" if p["enable"] else ""
        return (text + f"\n\nExample: just after reset, `{d}` = " + ", ".join(map(str, ex_in))
                + f" at successive rising edges{held} gives {shown} = " + ", ".join(show(x) for x in ex_out)
                + " after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", ins, outs, body)
