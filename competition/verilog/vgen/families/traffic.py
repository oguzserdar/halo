"""Traffic-light controller: timed green, yellow and red phases with a request input that ends or holds green.

A control-logic training family (operations.json, operation timed_phase_controller). The machine is built from the
parameters (vgen/ctrl.py); the spec describes the timing, never a state table. The machine has green + yellow + red
states: 5 to 13 in the train region, 13 to 19 in the eval region.
"""

from vgen import ctrl

NAME = "traffic"
HELDOUT = False
REGIONS = {"train": range(2, 6), "eval": range(6, 9)}  # green and red lengths
ENCODINGS = {
    "onehot": {"G": 0b001, "Y": 0b010, "R": 0b100},
    "code": {"G": 0b01, "Y": 0b10, "R": 0b00},
}


def draw(rng, region):
    return {
        "green": rng.choice(REGIONS[region]),
        "yellow": rng.choice([1, 2, 3]),
        "red": rng.choice(REGIONS[region]),
        "req": rng.choice(["early", "hold"]),
        "start": rng.choice(["R", "G"]),
        "enc": rng.choice(sorted(ENCODINGS)),
        "reset_low": rng.choice([False, True]),
    }


def machine(p):
    length = {"G": p["green"], "Y": p["yellow"], "R": p["red"]}
    after = {"G": "Y", "Y": "R", "R": "G"}

    def step(s, req):
        phase, t = s
        if phase == "G" and req and p["req"] == "early":
            return ("Y", 0)
        if phase == "G" and req and p["req"] == "hold" and t == length["G"] - 1:
            return s
        return (phase, t + 1) if t + 1 < length[phase] else (after[phase], 0)

    return ctrl.machine([(p["start"], 0)], step, lambda s: ENCODINGS[p["enc"]][s[0]], 1)


REQ = {
    "early": "If `{q}` is 1 at a rising edge while the light is green, green ends at that edge: the light is yellow "
    "after it (its yellow phase starts there), however long green has lasted. `{q}` is ignored in yellow and red.",
    "hold": "If `{q}` is 1 at the rising edge that would end green (green has already shown for its {g} cycles), "
    "green is held for one more cycle instead; it ends at the first such edge where `{q}` is 0. `{q}` is ignored "
    "at every other edge.",
}
ENC = {
    "onehot": "`{l}` is one-hot: `{l}` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red.",
    "code": "`{l}` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red.",
}
WORD = {"G": "green", "Y": "yellow", "R": "red"}
PHRASES = (
    "Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, "
    "red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising "
    "edges): green {g}, yellow {y}, red {r}. {enc} {req} `{rst}` is a synchronous reset, active {lvl}: on a rising "
    "edge where it is active the controller restarts at the first cycle of {start}.",
    "Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases "
    "green ({g} cycles), yellow ({y} cycles) and red ({r} cycles), then back to green. {enc} {req} Reset `{rst}` "
    "(synchronous, active {lvl}) puts the light at the start of a fresh {start} phase.",
)


def build(p, surface, stimulus, module_name):
    q, light = surface.choice([("req", "light"), ("ped", "lamp"), ("sensor", "sig"), ("walk", "lights")])
    width = 3 if p["enc"] == "onehot" else 2
    fsm = machine(p)
    ex_in = [0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0]
    ex_out = [fsm["out"][s] for s in _run(fsm, ex_in)]

    def body(rst, lvl):
        text = surface.choice(PHRASES).format(
            g=p["green"], y=p["yellow"], r=p["red"], enc=ENC[p["enc"]].format(l=light),
            req=REQ[p["req"]].format(q=q, g=p["green"]), rst=rst, lvl=lvl, start=WORD[p["start"]],
        )
        shown = ", ".join(f"{width}'b{v:0{width}b}" for v in ex_out)
        return (text + f"\n\nExample: just after reset, `{q}` = " + ", ".join(map(str, ex_in))
                + f" at successive rising edges gives `{light}` = {shown} after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(q, 1)], [(light, width)], body)


def _run(fsm, inputs):
    s, out = 0, []
    for a in inputs:
        s = fsm["next"][s][a]
        out.append(s)
    return out
