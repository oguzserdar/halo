"""Hand-calculated traces for the control families. The examples in their prompts, the bench's expected values and the
reference all come from one transition table, so a wrong table would agree with itself everywhere. Each trace below
was worked out by hand from the prompt's wording; the table must reproduce it, and so must the reference in Icarus.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402
from vgen.families import build_item, handshake, traffic, vending  # noqa: E402
from vgen.items import render_files, write_dir  # noqa: E402

# Handshake: inputs (in_valid, in_data, out_ready) at successive edges after reset, outputs (in_ready, out_valid,
# out_data) after each edge.
HANDSHAKE = [
    # Two entries, width 1, empty shows 0.
    ({"depth": 2, "w": 1, "empty_data": "zero"}, [
        ((1, 1, 0), (1, 1, 1)),  # 1 enters: [1]
        ((1, 0, 0), (0, 1, 1)),  # 0 enters: [1, 0], full
        ((1, 1, 1), (1, 1, 0)),  # full before the edge, so nothing enters; 1 leaves: [0]
        ((1, 1, 1), (1, 1, 1)),  # simultaneous: 0 leaves and 1 enters at the same edge: [1]
        ((0, 0, 1), (1, 0, 0)),  # 1 leaves: empty, out_data 0
    ]),
    # One entry, width 1, empty keeps the last word that left.
    ({"depth": 1, "w": 1, "empty_data": "hold"}, [
        ((1, 1, 0), (0, 1, 1)),  # 1 enters: full
        ((1, 0, 1), (1, 0, 1)),  # 1 leaves; in_ready was 0 before the edge, so 0 does not enter; empty shows 1
        ((1, 0, 1), (0, 1, 0)),  # empty before the edge: 0 enters, nothing leaves
        ((0, 1, 1), (1, 0, 0)),  # 0 leaves: empty shows 0, the last word that left
    ]),
]
# Vending: coin codes after reset, then (vend, change or credit) after each edge.
VENDING = [
    # Price 3, coins 1, 2, 5, excess returned as change.
    ({"price": 3, "coins": "125", "excess": "change"}, [
        (2, (0, 0)),  # credit 2
        (1, (1, 0)),  # credit 3: exact payment sells with no change; credit back to 0
        (0, (0, 0)),
        (3, (1, 2)),  # a 5 coin: sells, change 5 - 3 = 2
        (0, (0, 0)),  # change shows only in the sale cycle
    ]),
    # Price 4, coins 1, 2, 3, excess kept as credit (the second output shows the credit).
    ({"price": 4, "coins": "123", "excess": "keep"}, [
        (3, (0, 3)),  # credit 3
        (3, (1, 2)),  # 6: sells, 2 stays
        (2, (1, 0)),  # 2 + 2 = 4: exact payment sells, nothing stays
        (1, (0, 1)),
    ]),
]
G, Y, R = 0b01, 0b10, 0b00  # the 2-bit code
# Traffic: request bits after reset, light after each edge.
TRAFFIC = [
    # Green 2, yellow 1, red 2, a request at green's final edge holds green; starts green.
    ({"green": 2, "yellow": 1, "red": 2, "req": "hold", "start": "G"}, [
        (0, G),  # green, second cycle: the next edge is green's final edge
        (1, G),  # request at the final edge: held one more cycle
        (1, G),  # still requested: held again
        (0, Y),  # no request at the final edge: yellow
        (0, R),  # yellow lasts 1
        (1, R),  # requests are ignored outside green
        (0, G),
    ]),
    # Green 3, yellow 2, red 2, a request in green ends it at once; starts red.
    ({"green": 3, "yellow": 2, "red": 2, "req": "early", "start": "R"}, [
        (1, R),  # ignored in red
        (0, G),
        (1, Y),  # request at the first green edge: yellow after it
        (0, Y),
        (0, R),
        (0, R),
        (0, G),
        (0, G),
        (0, G),
        (0, Y),  # green ran its full 3 cycles
    ]),
]


def run_table(fsm, words):
    s, out = 0, []
    for a in words:
        s = fsm["next"][s][a]
        out.append(fsm["out"][s])
    return out


def handshake_words(p, trace):
    w = p["w"]
    words = [v << (w + 1) | d << 1 | r for (v, d, r), _ in trace]
    expected = [ir << (w + 1) | ov << w | d for _, (ir, ov, d) in trace]
    return words, expected


def vending_words(p, trace):
    if p["excess"] == "keep":
        width = (p["price"] - 1 + max(vending.COINS[p["coins"]])).bit_length()
    else:
        width = max(vending.COINS[p["coins"]]).bit_length()
    return [c for c, _ in trace], [v << width | x for _, (v, x) in trace]


def unpack(ports, word):
    out = {}
    for name, w in reversed(ports):
        out[name] = word & ((1 << w) - 1)
        word >>= w
    return out


def reset_out(fam, p):
    """The outputs in the reset state, by hand: empty buffer (ready, not valid, 0), no sale (0, 0), the start light."""
    if fam is handshake:
        return 1 << (p["w"] + 1)
    if fam is vending:
        return 0
    return {"G": G, "R": R}[p["start"]]


CASES = (
    [(handshake, {**p, "reset_low": False}, *handshake_words(p, t)) for p, t in HANDSHAKE]
    + [(vending, {**p, "reset_low": False}, *vending_words(p, t)) for p, t in VENDING]
    + [(traffic, {**p, "enc": "code", "reset_low": False}, [q for q, _ in t], [o for _, o in t]) for p, t in TRAFFIC]
)


class HandTraces(unittest.TestCase):
    def test_tables_follow_the_hand_traces(self):
        for fam, p, words, expected in CASES:
            with self.subTest(family=fam.NAME, params=p):
                self.assertEqual(run_table(fam.machine(p), words), expected)

    def test_references_follow_the_hand_traces_in_icarus(self):
        simulated = 0
        for fam, p, words, expected in CASES:
            with self.subTest(family=fam.NAME, params=p):
                item = build_item(fam, p, random.Random(0), random.Random(0))
                (rst, _), *ins = item.inputs
                # The input and output ports are packed MSB-first in declaration order, as in the table words.
                vectors = [({rst: 1, **unpack(ins, 0)}, unpack(item.outputs, reset_out(fam, p)))]
                vectors += [({rst: 0, **unpack(ins, a)}, unpack(item.outputs, y)) for a, y in zip(words, expected)]
                with tempfile.TemporaryDirectory() as tmp:
                    write_dir(Path(tmp), render_files(item, vectors))
                    v = score.score(tmp, item.ref)
                self.assertEqual((v["status"], v["passed"], v["total"]), ("ran", len(vectors), len(vectors)),
                                 v["reason"][:300])
                simulated += 1
        self.assertEqual(simulated, len(CASES))

    def test_one_entry_prompts_promise_no_same_edge_transfer(self):
        for depth in (1, 2):
            for seed in range(8):
                p = {"depth": depth, "w": 1, "empty_data": "zero", "reset_low": False}
                spec = build_item(handshake, p, random.Random(seed), random.Random(seed)).spec
                with self.subTest(depth=depth, seed=seed):
                    self.assertEqual("can happen at the same edge" in spec, depth == 2)
                    self.assertEqual("never enters and leaves at the same edge" in spec, depth == 1)
                    self.assertNotIn("fewer than 1 words", spec)


if __name__ == "__main__":
    unittest.main()
