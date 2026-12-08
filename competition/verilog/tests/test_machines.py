"""Machine signatures, the hand-train machines, and the draws the held families refuse.
Run: python3 -m unittest discover -s tests -v"""

import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import generate  # noqa: E402
from vgen import machines  # noqa: E402
from vgen.families import FAMILIES, Refused, draw_params, hamming, is_admissible, randfsm, validate_params  # noqa: E402
from vgen.items import identity  # noqa: E402

# A legal four-state randfsm draw that is the whole hand-train edge_detector, rise and fall packed in one port.
EDGE_FSM = {"states": 4, "nin": 1, "nout": 2, "next": [[0, 1], [3, 2], [3, 2], [0, 1]], "out": [0, 2, 0, 1],
            "reset_low": False}


class Signatures(unittest.TestCase):
    def test_relabelled_states_bit_order_and_split_ports_give_one_signature(self):
        sig = machines.canonical_signature(1, EDGE_FSM["next"], EDGE_FSM["out"])
        # States 1 and 3 swapped, the output bits swapped, and a constant third output bit added.
        nxt = [[0, 3], [0, 3], [1, 2], [1, 2]]
        self.assertEqual(machines.canonical_signature(1, nxt, [4, 4 | 1, 4, 4 | 2]), sig)
        # One destination changed: another function.
        self.assertNotEqual(machines.canonical_signature(1, [[0, 1], [3, 2], [3, 3], [0, 1]], EDGE_FSM["out"]), sig)

    def test_input_bit_order_does_not_matter(self):
        nxt = [[0, 1, 0, 2], [1, 1, 2, 0], [2, 0, 1, 1]]
        swapped = [[row[0], row[2], row[1], row[3]] for row in nxt]
        out = [0, 1, 1]
        self.assertEqual(machines.canonical_signature(2, nxt, out), machines.canonical_signature(2, swapped, out))

    def test_an_input_that_never_matters_is_projected_away(self):
        sig = machines.canonical_signature(1, EDGE_FSM["next"], EDGE_FSM["out"])
        ignored = [[row[a & 1] for a in range(4)] for row in EDGE_FSM["next"]]
        self.assertEqual(machines.canonical_signature(2, ignored, EDGE_FSM["out"]), sig)
        # An input that only matters in one state is kept.
        used = [row[:] for row in ignored]
        used[2][3] = 0
        self.assertNotEqual(machines.canonical_signature(2, used, EDGE_FSM["out"]), sig)

    def test_unreachable_and_equivalent_states_are_ignored(self):
        sig = machines.canonical_signature(1, EDGE_FSM["next"], EDGE_FSM["out"])
        # State 4 is unreachable; state 5 duplicates state 2.
        nxt = [[0, 1], [3, 5], [3, 2], [0, 1], [4, 4], [3, 2]]
        self.assertEqual(machines.canonical_signature(1, nxt, [0, 2, 0, 1, 3, 0]), sig)

    def test_per_bit_signatures_find_one_shared_output(self):
        whole, bits = machines.machine_signatures(1, EDGE_FSM["next"], EDGE_FSM["out"])
        self.assertEqual(whole, machines.canonical_signature(1, EDGE_FSM["next"], EDGE_FSM["out"]))
        self.assertEqual(len(bits), 2)
        # A machine with the rise output alone shares one bit signature, not the whole one.
        rise = [o >> 1 & 1 for o in EDGE_FSM["out"]]
        r_whole, r_bits = machines.machine_signatures(1, EDGE_FSM["next"], rise)
        self.assertNotEqual(r_whole, whole)
        self.assertTrue(r_bits & bits)
        self.assertEqual(r_bits, {r_whole})

    def test_an_inverted_bit_has_the_same_signature(self):
        rise = [o >> 1 & 1 for o in EDGE_FSM["out"]]
        _, bits = machines.machine_signatures(1, EDGE_FSM["next"], rise)
        _, inverted = machines.machine_signatures(1, EDGE_FSM["next"], [1 - r for r in rise])
        self.assertEqual(bits, inverted)

    def test_order_cap(self):
        self.assertTrue(machines.orders_complete(6))
        self.assertFalse(machines.orders_complete(7))


def relabelled(nin: int, nxt: list, out: list, rng: random.Random) -> tuple[list, list]:
    """The same machine with its non-reset states renumbered, its input bits permuted, its output bits permuted and
    some of them inverted (every input and output bit is used, including constant ones)."""
    n, width = len(nxt), max(max(out).bit_length(), 1)
    order = [0] + rng.sample(range(1, n), n - 1)
    new_of = {old: new for new, old in enumerate(order)}
    iperm = rng.sample(range(nin), nin)
    word = [sum((a >> i & 1) << iperm[i] for i in range(nin)) for a in range(1 << nin)]
    operm, flip = rng.sample(range(width), width), rng.getrandbits(width)
    table = [[0] * (1 << nin) for _ in range(n)]
    for s in range(n):
        for a in range(1 << nin):
            table[new_of[s]][word[a]] = new_of[nxt[s][a]]
    outs = [0] * n
    for s in range(n):
        outs[new_of[s]] = sum((((out[s] ^ flip) >> b) & 1) << operm[b] for b in range(width))
    return table, outs


class OneSignature(unittest.TestCase):
    """funcdedupe's machine layer and randfsm's refusal share these signatures; they must not depend on state
    numbering, input or output bit order, or output polarity, and must still tell different machines apart."""

    def machines_under_test(self) -> list:
        rng = random.Random(11)
        draws = [FAMILIES["randfsm"].draw(rng, region) for region in ("train", "eval") for _ in range(150)]
        # Hand machines whose input orders can all be tried (lfsr8_step's ten inputs would take minutes per order cap).
        hand = [m for m in machines.hand_train_machines().values() if machines.orders_complete(m[0])]
        return [(p["nin"], p["next"], p["out"]) for p in draws] + hand

    def test_relabelling_keeps_both_signatures(self):
        rng = random.Random(5)
        for k, (nin, nxt, out) in enumerate(self.machines_under_test()):
            with self.subTest(k):
                table, outs = relabelled(nin, nxt, out, rng)
                self.assertEqual(machines.machine_signatures(nin, table, outs), machines.machine_signatures(nin, nxt, out))

    def test_raw_equality_is_kept_and_different_behaviour_is_kept_apart(self):
        found = self.machines_under_test()
        sigs = [machines.machine_signatures(*m)[0] for m in found]
        raw = [machines.canonical_signature(nin, nxt, out) for nin, nxt, out in found]
        for i in range(len(found)):
            for j in range(i + 1, len(found)):
                if raw[i] == raw[j]:
                    self.assertEqual(sigs[i], sigs[j])
        # Different behaviour stays apart: the edge detector against the same table with one transition moved.
        moved = [[0, 1], [3, 2], [3, 3], [0, 1]]
        self.assertNotEqual(machines.machine_signatures(1, moved, EDGE_FSM["out"])[0],
                            machines.machine_signatures(1, EDGE_FSM["next"], EDGE_FSM["out"])[0])

    def test_funcdedupe_uses_these_signatures(self):
        source = (ROOT / "funcdedupe.py").read_text()
        self.assertIn("machines.machine_signatures(", source)
        for own in ("def canonical_machine(", "def machine_signatures(", "def moore_blocks(", "MAX_INPUT_ORDERS ="):
            self.assertNotIn(own, source)


class HandMachines(unittest.TestCase):
    def test_every_sequential_hand_train_task_has_a_model_matching_its_golden(self):
        tasks = machines.hand_train_seq_tasks()
        self.assertEqual(set(tasks), set(machines.STEP_MODELS))
        for task in tasks:
            with self.subTest(task=task):
                machines.check_model(task)

    def test_a_model_that_drifts_from_its_golden_is_refused(self):
        init, step, output = machines.STEP_MODELS["fifo4_flags"]
        wrong = (init, lambda c, ins: min(step(c, ins), 3), output)  # full at 3 instead of 4
        with patch.dict(machines.STEP_MODELS, {"fifo4_flags": wrong}):
            with self.assertRaisesRegex(ValueError, "fifo4_flags: step model gives"):
                machines.check_model("fifo4_flags")

    def test_exploration_bound_raises_instead_of_cutting_short(self):
        with patch.object(machines, "MAX_STATES", 100):
            with self.assertRaisesRegex(ValueError, "more than 100 reachable states"):
                machines.explore("sipo_shift8")

    def test_edge_detector_machine(self):
        nin, nxt, out = machines.hand_train_machines()["edge_detector"]
        self.assertEqual((nin, len(nxt)), (1, 4))
        self.assertEqual(sorted(out), [0, 0, 1, 2])


class RandfsmRefusesHandMachines(unittest.TestCase):
    def test_edge_detector_table_is_refused(self):
        self.assertEqual(identity("randfsm", EDGE_FSM), "68af94323b1fde25")
        self.assertEqual(machines.hand_train_signatures()[
            machines.canonical_signature(1, EDGE_FSM["next"], EDGE_FSM["out"])], "edge_detector")
        self.assertFalse(is_admissible(randfsm, EDGE_FSM))
        for low in (False, True):
            with self.assertRaisesRegex(Refused, "edge_detector"):
                validate_params(randfsm, {**EDGE_FSM, "reset_low": low}, "eval")

    def test_fifo4_count_bits_are_refused_alone_inverted_and_packed(self):
        nin, nxt, out = machines.hand_train_machines()["fifo4_flags"]
        count = [o >> 2 for o in out]  # fifo4_flags packs count, full, empty
        tables = {"count": (3, count), "count bit 0": (1, [c & 1 for c in count]),
                  "count bit 0 inverted": (1, [1 - (c & 1) for c in count]),
                  "count bit 2": (1, [c >> 2 & 1 for c in count])}
        for name, (nout, words) in tables.items():
            p = {"states": len(nxt), "nin": nin, "nout": nout, "next": nxt, "out": words, "reset_low": True}
            with self.subTest(name):
                with self.assertRaisesRegex(Refused, "fifo4_flags"):
                    validate_params(randfsm, p, "eval")

    def test_a_draw_that_ignores_an_input_is_refused(self):
        # Four states, two input bits, one of them never read: edge_detector on the other bit.
        for kept in (0, 1):
            nxt = [[EDGE_FSM["next"][s][a >> kept & 1] for a in range(4)] for s in range(4)]
            p = {**EDGE_FSM, "nin": 2, "next": nxt}
            with self.subTest(kept_bit=kept):
                with self.assertRaisesRegex(Refused, "edge_detector"):
                    validate_params(randfsm, p, "eval")

    def test_other_draws_still_pass(self):
        rng, kept = random.Random(5), 0
        for _ in range(100):
            p = draw_params(randfsm, rng, "eval")
            if is_admissible(randfsm, p):
                validate_params(randfsm, p, "eval")
                kept += 1
        self.assertGreater(kept, 90)

    def test_plan_never_holds_a_hand_machine(self):
        sigs = machines.hand_train_signatures()
        for split, seed in (("eval", 5), ("dev", 3), ("val", 4)):
            for _, name, p in generate.plan(split, seed, 400, ["randfsm"]):
                self.assertNotIn(machines.canonical_signature(p["nin"], p["next"], p["out"]), sigs)


class SecdedDecodeRefused(unittest.TestCase):
    SECDED8 = {"code": "8_4", "op": "decode", "first_at": "lsb", "data_order": "asc"}

    def test_refused_in_every_region(self):
        for first in ("lsb", "msb"):
            for order in ("asc", "desc"):
                p = {**self.SECDED8, "first_at": first, "data_order": order}
                with self.subTest(p=p):
                    self.assertFalse(is_admissible(hamming, p))
                    with self.assertRaisesRegex(Refused, "parity"):
                        validate_params(hamming, p, "eval")

    def test_other_hamming_shapes_pass(self):
        for p in ({**self.SECDED8, "op": "encode"}, {**self.SECDED8, "code": "16_11"}, {**self.SECDED8, "code": "7_4"}):
            with self.subTest(p=p):
                validate_params(hamming, p, "eval")

    def test_no_held_split_plans_it(self):
        for split in ("eval", "dev", "val", "eval-params"):
            families = [f for f in generate.eligible(split) if f == "hamming"]
            for _, _, p in generate.plan(split, 1, 200, families) if families else []:
                self.assertNotEqual((p["code"], p["op"]), ("8_4", "decode"))
        # Every other shape is still drawn: 5 codes x 2 ops x 4 layouts, less the 4 refused layouts.
        self.assertEqual(len(generate.plan("eval", 1, 40, ["hamming"])), 36)


class MalformedParameters(unittest.TestCase):
    def test_null_lfsr_taps_are_a_value_error(self):
        p = {"n": 8, "form": "galois", "dir": "left", "taps": None, "seed": 1, "load": False, "reset_low": False}
        with self.assertRaises(ValueError):
            validate_params(FAMILIES["lfsr"], p, "train")


if __name__ == "__main__":
    unittest.main()
