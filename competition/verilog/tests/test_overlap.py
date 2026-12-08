"""overlap.py loads each side through the strict task-set loader, refuses an unverified side, and prints every hit at
full precision.
Run: python3 -m unittest discover -s tests -v"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_tasksets import generated_set

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, "overlap.py", *map(str, args)], cwd=ROOT, capture_output=True, text=True)


class Overlap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name)
        cls.evalset = generated_set(cls.tmp / "eval", "eval", [("gray", {"dir": "b2g", "n": 4}),
                                                               ("gray", {"dir": "g2b", "n": 5})])

    def test_repeatable_sides_and_every_hit_printed(self):
        train = generated_set(self.tmp / "train", "train", [("bitcount", {"n": 4, "count": "ones"})])
        r = run("--train", train, "--train", "hand-train", "--eval", "hand-heldout", "--eval", self.evalset,
                "--threshold", "0.99")
        self.assertIn(r.returncode, (0, 1), r.stderr)
        summary = json.loads(r.stdout.splitlines()[0])
        self.assertEqual((summary["train"], summary["eval"]), (17, 9))
        many = generated_set(self.tmp / "many", "eval", [("gray", {"dir": d, "n": n}) for d in ("b2g", "g2b")
                                                         for n in range(3, 14)])
        r = run("--train", "hand-train", "--eval", "hand-heldout", "--eval", many, "--threshold", "1e-9")
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(lines[0])["flagged"], 29)
        self.assertEqual(len(lines) - 1, 29, "every flagged item is printed, well past any cut at 20")

    def test_manifestless_side_refused(self):
        folder = self.tmp / "partial"
        shutil.copytree(self.evalset, folder)
        (folder / "manifest.jsonl").unlink()
        r = run("--train", "hand-train", "--eval", folder)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no manifest.jsonl", r.stderr)

    def test_manifest_must_match_its_folder(self):
        folder = self.tmp / "short"
        shutil.copytree(self.evalset, folder)
        shutil.rmtree(next(p for p in folder.iterdir() if p.is_dir()))
        r = run("--train", "hand-train", "--eval", folder)
        self.assertEqual(r.returncode, 2)
        self.assertIn("1 missing", r.stderr)

    def test_threshold_must_be_finite_and_in_range(self):
        for bad in ("nan", "inf", "0", "-0.1", "1.5"):
            with self.subTest(bad):
                r = run("--train", "hand-train", "--eval", "hand-heldout", "--threshold", bad)
                self.assertEqual(r.returncode, 2)
                self.assertIn("threshold", r.stderr)

    def test_side_in_wrong_role_refused(self):
        r = run("--train", "hand-heldout", "--eval", self.evalset)
        self.assertEqual(r.returncode, 2)
        self.assertIn("role hand-heldout", r.stderr)


if __name__ == "__main__":
    unittest.main()
