"""Shapes whose output computes a function the hand tasks hold are never drawn: an 8-bit unsigned less-than (the
hand-heldout abs_diff8.a_lt_b, in either operand order, or its complement) from satarith, absdiff or compare, and a
4-bit CRC step, one of whose output bits is bit 0 of a 4-bit absolute difference.
Run: python3 -m unittest discover -s tests -v"""

import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import generate  # noqa: E402
from vgen.families import FAMILIES, Refused, _support, absdiff, compare, is_admissible, satarith  # noqa: E402
from vgen.families import validate_params  # noqa: E402
from vgen.items import identity  # noqa: E402

# A bit that differs from a < b on some of these pairs differs on all 65,536; equal ones are flagged (a superset).
PAIRS = [(a, b) for a in (0, 1, 127, 128, 254, 255) for b in (0, 1, 127, 128, 254, 255)]
PAIRS += list(zip(random.Random(1).choices(range(256), k=2000), random.Random(2).choices(range(256), k=2000)))


def column(bits) -> int:
    return sum(bit << i for i, bit in enumerate(bits))


LT = column(int(a < b) for a, b in PAIRS)
GT = column(int(a > b) for a, b in PAIRS)
ALL = (1 << len(PAIRS)) - 1
FORBIDDEN = {LT, GT, LT ^ ALL, GT ^ ALL}  # a < b in either operand order, or its complement


def output_bits(family, p) -> list[int]:
    """One column (over PAIRS) per bit of every output port of an 8-bit two-operand draw."""
    ports = []
    for a, b in PAIRS:
        out = family.golden(p, a, b)
        if isinstance(out, dict):
            ports.append(list(out.values()))
        else:
            ports.append(list(out) if p.get("flag") else [out[0]])  # the flag port exists only when drawn
    widths = [8] * len(ports[0])
    return [column(row[k] >> i & 1 for row in ports) for k, w in enumerate(widths) for i in range(w)]


class EightBitLessThan(unittest.TestCase):
    def test_the_cited_training_draw_is_refused(self):
        p = {"n": 8, "op": "sub", "signed": False, "flag": True}
        self.assertEqual(identity("satarith", p), "ef0b35e385bc15d1")
        with self.assertRaisesRegex(Refused, "less-than"):
            validate_params(satarith, p, "train")
        self.assertNotIn(p, [q for _, name, q in generate.plan("train", 1, 900, ["satarith"])])

    def test_no_admitted_8_bit_shape_has_a_less_than_bit(self):
        checked = 0
        for family in (satarith, compare, absdiff):
            for region in ("eval",) if family.HELDOUT else ("train", "eval"):
                for text in sorted(_support(family.NAME, region)):
                    p = json.loads(text)
                    if p["n"] != 8 or not is_admissible(family, p):
                        continue
                    with self.subTest(family=family.NAME, params=p):
                        hits = [i for i, bit in enumerate(output_bits(family, p)) if bit in FORBIDDEN]
                        self.assertEqual(hits, [], "output bits equal to a < b or its complement")
                    checked += 1
        self.assertGreater(checked, 10)

    def test_every_refused_compare_shape_is_unsigned_8_bit(self):
        for text in _support("compare", "train"):
            p = json.loads(text)
            self.assertEqual(not is_admissible(compare, p), p["n"] == 8 and not p["signed"], p)


class FourBitCrc(unittest.TestCase):
    def test_w4_is_refused_and_its_output_holds_absdiff_bit_0(self):
        for p, item_id in (({"w": 4, "poly": 1, "k": 4, "order": "msb"}, "6be0d083841539d5"),
                           ({"w": 4, "poly": 15, "k": 4, "order": "msb"}, "69eca4d183cdc3c3")):
            self.assertEqual(identity("crcstep", p), item_id)
            with self.assertRaisesRegex(Refused, "4-bit"):
                validate_params(FAMILIES["crcstep"], p, "train")
            # Why: some output bit is the XOR of the operands' low bits, bit 0 of |crc - data|.
            pairs = [(c, d) for c in range(16) for d in range(16)]
            target = [(c ^ d) & 1 for c, d in pairs]
            outs = [FAMILIES["crcstep"].golden(p, c, d) for c, d in pairs]
            self.assertIn(target, [[o >> i & 1 for o in outs] for i in range(4)])

    def test_the_training_plan_draws_no_w4_and_other_widths_stay(self):
        widths = {p["w"] for _, _, p in generate.plan("train", 1, 200, ["crcstep"])}
        self.assertNotIn(4, widths)
        self.assertEqual(widths, {5, 6, 7, 8})


if __name__ == "__main__":
    unittest.main()
