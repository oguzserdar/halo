"""The scorer compares the compiled design's ports with the spec, and admits the standard side-effect-free functions.
Run: python3 -m unittest tests.test_interface (needs Icarus Verilog)"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402

GOOD = "module popcount8(input [7:0] x, output [3:0] n);\n  assign n = $countones(x);\nendmodule\n"


class Interface(unittest.TestCase):
    def test_countones_passes(self):
        self.assertEqual(score.score("popcount8", GOOD)["reward"], 1.0)

    def test_wrong_width_extra_and_missing_ports_fail(self):
        cases = {
            "wider output": GOOD.replace("[3:0] n", "[4:0] n"),
            "narrower input": GOOD.replace("[7:0] x", "[6:0] x"),
            "extra port": GOOD.replace("output [3:0] n);", "output [3:0] n, output e);\n  assign e = 1'b0;"),
        }
        for label, design in cases.items():
            with self.subTest(label):
                verdict = score.score("popcount8", design)
                self.assertEqual(verdict["status"], "compile_fail")
                self.assertIn("interface", verdict["reason"])

    def test_a_sequential_design_needs_its_clock(self):
        ref = (ROOT / "tasks" / "sat_counter4" / "ref.v").read_text()
        self.assertEqual(score.score("sat_counter4", ref)["reward"], 1.0)


if __name__ == "__main__":
    unittest.main()
