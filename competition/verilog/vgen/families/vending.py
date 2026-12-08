"""Vending controller: coins add credit; reaching the price vends for one cycle and returns change or keeps it.

A control-logic training family (operations.json, operation credit_vending). The machine is built from the parameters
(vgen/ctrl.py); the spec describes the behaviour, never a state table.
"""

from vgen import ctrl

NAME = "vending"
HELDOUT = False
REGIONS = {"train": [*range(3, 8), *range(11, 16)], "eval": range(8, 11)}  # price
COINS = {"125": (1, 2, 5), "123": (1, 2, 3), "124": (1, 2, 4), "135": (1, 3, 5), "235": (2, 3, 5)}  # values of
# coin codes 1, 2 and 3 (code 0 is no coin)
# Coin sets each region draws from; the eval region keeps its original two, so its draws are unchanged.
COIN_SETS = {"train": sorted(COINS), "eval": ["123", "125"]}


def draw(rng, region):
    return {
        "price": rng.choice(REGIONS[region]),
        "coins": rng.choice(COIN_SETS[region]),
        "excess": rng.choice(["change", "keep"]),
        "reset_low": rng.choice([False, True]),
    }


def admissible(p):
    """Kept credit stays below price + largest coin only if no coin is worth more than the price: one item sells per
    edge, so a bigger coin grows the credit on every edge and the machine has no end."""
    return p["excess"] != "keep" or max(COINS[p["coins"]]) <= p["price"]


def _cw(p):
    return max(COINS[p["coins"]]).bit_length()


def machine(p):
    """State (credit, vend, change): after each edge the credit held, whether this cycle vends, and the change."""
    price, values = p["price"], (0,) + COINS[p["coins"]]
    keep = p["excess"] == "keep"

    def step(s, coin):
        total = s[0] + values[coin]
        if total >= price:
            extra = total - price
            return (extra, 1, 0) if keep else (0, 1, extra)
        return (total, 0, 0)

    if keep:
        width = (price - 1 + max(values)).bit_length()

        def out(s):
            return s[1] << width | s[0]
    else:
        def out(s):
            return s[1] << _cw(p) | s[2]

    return ctrl.machine([(0, 0, 0)], step, out, 2)


PHRASES = (
    "Behaviour: a vending controller, sequential on the rising edge of `clk`. `{c}` reports the coin inserted at each "
    "rising edge: 2'd0 none, 2'd1 a coin worth {v1}, 2'd2 a coin worth {v2}, 2'd3 a coin worth {v3}. At each edge the "
    "coin's value is added to the credit held. If the credit then reaches the price of {price} or more, an item is "
    "sold: `{vend}` is 1 for the cycle after that edge (0 otherwise) and {excess} {rst_s}",
    "Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for {price} units. "
    "Each rising edge adds the value of `{c}` to the credit (code 0: nothing, 1: {v1}, 2: {v2}, 3: {v3}). When the "
    "credit after an edge is at least {price}, `{vend}` reads 1 until the next edge and {excess} {rst_s}",
)
EXCESS = {
    "change": "the credit goes back to 0 while `{chg}` shows the excess (credit minus {price}) for that same cycle; "
    "`{chg}` is 0 in every cycle without a sale.",
    "keep": "the excess (credit minus {price}) stays as credit for the next purchase. `{chg}` always shows the credit "
    "held after the latest edge.",
}


def build(p, surface, stimulus, module_name):
    c, vend, chg = surface.choice([("coin", "vend", "change"), ("cin", "dispense", "ret"), ("money", "sell", "back"),
                                   ("c", "v", "q")])
    keep = p["excess"] == "keep"
    if keep:
        chg = {"change": "credit", "ret": "bal", "back": "held", "q": "q"}[chg]
        width = (p["price"] - 1 + max(COINS[p["coins"]])).bit_length()
    else:
        width = _cw(p)
    outs = [(vend, 1), (chg, width)]
    fsm = machine(p)
    v1, v2, v3 = COINS[p["coins"]]
    ex_in = [1, 2, 3, 0, 3, 3, 1, 0]
    s, ex_out = 0, []
    for a in ex_in:
        s = fsm["next"][s][a]
        ex_out.append(fsm["out"][s])

    def body(rst, lvl):
        rst_s = (f"`{rst}` is a synchronous reset, active {lvl}: on a rising edge where it is active the credit "
                 f"becomes 0 and both outputs become 0, whatever `{c}` is.")
        text = surface.choice(PHRASES).format(
            c=c, vend=vend, price=p["price"], v1=v1, v2=v2, v3=v3,
            excess=EXCESS[p["excess"]].format(chg=chg, price=p["price"]), rst_s=rst_s,
        )
        pairs = ", ".join(f"({o >> width}, {o & ((1 << width) - 1)})" for o in ex_out)
        return (text + f"\n\nExample: just after reset, `{c}` = " + ", ".join(f"2'd{a}" for a in ex_in)
                + f" at successive rising edges gives (`{vend}`, `{chg}`) = {pairs} after those edges.")

    return ctrl.build_item(NAME, p, fsm, surface, stimulus, module_name, "rst", [(c, 2)], outs, body)
