"""Parameters read from a file are checked against what a family's draw() returns for the destination region before
anything is built from them; draws themselves are finite.
Run: python3 -m unittest discover -s tests -v"""

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import generate  # noqa: E402
from vgen.families import FAMILIES, SPLIT, build_item, draw_params, is_admissible, prienc, randfsm  # noqa: E402
from vgen.families import Refused, validate_params  # noqa: E402
from vgen.items import identity  # noqa: E402

# Immutable: the retired official and dev draws (regeneration never changes them).
ARCHIVES = sorted((ROOT / "items" / "retired-0b63d4ba").glob("*.manifest.jsonl"))
# Parameters no draw returns for the region, each with what is wrong.
REFUSED = [
    ("prienc", "train", {"n": 12, "prio": "high", "out": "index"}, "held-out size in train"),
    ("prienc", "eval", {"n": 1, "prio": "high", "out": "index"}, "one-bit encoder"),
    ("bitcount", "train", {"n": True, "count": "ones"}, "bool for an int"),
    ("bitcount", "train", {"n": 5.0, "count": "ones"}, "float for an int"),
    ("bitcount", "train", {"n": 5, "count": "ones", "extra": 1}, "extra field"),
    ("bitcount", "train", {"n": 5}, "missing field"),
    ("seqdetect", "eval", {"pattern": "1100", "overlap": True, "reset_low": False}, "non-canonical overlap"),
    ("handshake", "train", {"depth": 2, "w": 2, "empty_data": "hold", "reset_low": False}, "held-out shape"),
    ("handshake", "eval", {"depth": 3, "w": 3, "empty_data": "hold", "reset_low": False}, "shape outside both"),
    ("vending", "train", {"price": 3, "coins": "125", "excess": "keep", "reset_low": False}, "inadmissible"),
    ("crcstep", "train", {"w": 5, "poly": 4, "k": 1, "order": "msb"}, "even polynomial"),
    ("crcstep", "train", {"w": 5, "poly": 33, "k": 1, "order": "msb"}, "polynomial too wide"),
    ("lfsr", "train", {"n": 5, "form": "galois", "dir": "left", "taps": [3, 1], "seed": 1, "load": False,
                       "reset_low": False}, "unsorted taps"),
    ("lfsr", "train", {"n": 5, "form": "fibonacci", "dir": "left", "taps": [1], "seed": 1, "load": False,
                       "reset_low": False}, "fibonacci without the outgoing bit"),
    ("lfsr", "train", {"n": 5, "form": "galois", "dir": "left", "taps": [1], "seed": 0, "load": False,
                       "reset_low": False}, "zero seed"),
    ("randfsm", "eval", {"states": 3, "nin": 1, "nout": 1, "next": [[0, 0], [1, 2], [2, 1]], "out": [0, 1, 0],
                         "reset_low": False}, "unreachable states"),
    ("randfsm", "eval", {"states": 3, "nin": 1, "nout": 1, "next": [[1, 2], [2, 0]], "out": [0, 1, 0],
                         "reset_low": False}, "table missing a row"),
    ("randfsm", "eval", {"states": 3, "nin": 1, "nout": 1, "next": [[1, 2], [0, 0], [0, 0]], "out": [0, 1, 1],
                         "reset_low": False}, "two equivalent states"),
]


class StuckRng(random.Random):
    """Every randrange returns its lowest value: every drawn table sends all states to S0."""

    def randrange(self, start, stop=None, step=1):
        return 0 if stop is None else start


class Params(unittest.TestCase):
    def test_every_draw_validates(self):
        for name, fam in FAMILIES.items():
            for region in ("eval",) if fam.HELDOUT else ("train", "eval"):
                rng, checked = random.Random(name), 0
                for _ in range(200):
                    p = draw_params(fam, rng, region)
                    if is_admissible(fam, p):
                        validate_params(fam, p, region)
                        checked += 1
                with self.subTest(family=name, region=region):
                    self.assertGreater(checked, 0)

    def test_every_archived_row_of_an_eligible_family_validates(self):
        rows = flagged = secded = 0
        for manifest in ARCHIVES:
            for r in generate.manifest_rows(manifest):
                if SPLIT[r["family"]] == "train":
                    continue  # skipped by a dev, eval or val rebuild before validation
                with self.subTest(manifest=manifest.name, item=r["id"]):
                    p = r["params"]
                    if r["family"] == "absdiff" and p["flag"]:
                        # Retired: the flag is compare's less-than, so no rebuild may bring it back.
                        with self.assertRaises(ValueError):
                            validate_params(FAMILIES["absdiff"], p, "eval")
                        flagged += 1
                    elif r["family"] == "hamming" and (p["code"], p["op"]) == ("8_4", "decode"):
                        # Refused: its corrected flag is the input parity, a training popcount bit.
                        with self.assertRaises(Refused):
                            validate_params(FAMILIES["hamming"], p, "eval")
                        secded += 1
                    else:
                        validate_params(FAMILIES[r["family"]], p, "eval")
                rows += 1
        self.assertGreater(rows, 200)
        self.assertEqual(flagged, 15)  # 5 in dev-seed3, 10 in the retired eval-seed2
        self.assertEqual(secded, 4)  # 1 in dev-seed3, 3 in the retired eval-seed2

    def test_parameters_no_draw_returns_are_refused(self):
        for name, region, p, why in REFUSED:
            with self.subTest(why=why):
                with self.assertRaises(ValueError):
                    validate_params(FAMILIES[name], p, region)

    def test_from_manifest_refuses_a_row_outside_the_split_region(self):
        p = {"n": 12, "prio": "high", "out": "index"}  # held-out size, would enter train
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "manifest.jsonl"
            src.write_text(json.dumps({"split": "eval", "kept": 1}) + "\n"
                           + json.dumps({"id": identity("prienc", p), "family": "prienc", "params": p}) + "\n")
            r = subprocess.run([sys.executable, "generate.py", "--split", "train", "--seed", "1", "--n", "1",
                                "--from-manifest", src, "--out", Path(tmp) / "out"],
                               cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("cannot be rebuilt for split train", r.stderr)
            self.assertFalse((Path(tmp) / "out").exists())

    def test_absdiff_never_draws_the_less_than_flag(self):
        # The flag would be compare's less-than, a training function, inside a held-out family.
        absdiff = FAMILIES["absdiff"]
        for split in ("eval", "eval-params", "dev", "val"):
            for _, name, p in generate.plan(split, 5, 400, generate.eligible(split)):
                if name == "absdiff":
                    self.assertFalse(p["flag"], (split, p))
        for seed in range(200):
            p = draw_params(absdiff, random.Random(seed), "eval")
            self.assertIs(p["flag"], False)
            if seed < 5:
                item = build_item(absdiff, p, random.Random(seed), random.Random(seed))
                self.assertEqual(len(item.outputs), 1, item.outputs)
        with self.assertRaises(ValueError):
            validate_params(absdiff, {"n": 4, "signed": False, "flag": True}, "eval")

    def test_randfsm_redraws_are_capped(self):
        with self.assertRaisesRegex(ValueError, "draws"):
            randfsm.draw(StuckRng(1), "eval")

    def test_prienc_example_is_built_directly(self):
        for n in (2, 4, 16):
            for seed in range(20):
                p = {"n": n, "prio": "low", "out": "index"}
                item = build_item(prienc, p, random.Random(seed), random.Random(seed))
                ex = item.spec.split(f"{n}'b")[1][:n]
                self.assertGreaterEqual(ex.count("1"), 2, (n, seed, ex))
        with self.assertRaises(ValueError):  # no two bits to show
            build_item(prienc, {"n": 1, "prio": "low", "out": "index"}, random.Random(0), random.Random(0))


if __name__ == "__main__":
    unittest.main()
