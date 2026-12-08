"""Splits by operation: every generated family and hand-written task computes one operation (operations.json), and no
operation is computed in two splits (train, eval, val).
Run: python3 -m unittest discover -s tests -v"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import generate  # noqa: E402
import tasksets  # noqa: E402
from vgen.families import FAMILIES, OPERATION, OPERATIONS, SPLIT  # noqa: E402

HAND_SPLIT = {"train": "train", "heldout": "eval"}


def members():
    """(kind, name, operation, split it is used in) for every generated family and hand-written task."""
    out = [("family", name, OPERATION.get(name), SPLIT.get(name)) for name in FAMILIES]
    hand_op = {t: op for op, row in OPERATIONS.items() for t in row["hand_tasks"]}
    for side, ids in tasksets.hand_splits().items():
        if side in HAND_SPLIT:
            out += [("hand", t, hand_op.get(t), HAND_SPLIT[side]) for t in ids]
    return out


class Operations(unittest.TestCase):
    def test_every_member_has_exactly_one_operation(self):
        listed = [f for row in OPERATIONS.values() for f in row["families"]]
        hand = [t for row in OPERATIONS.values() for t in row["hand_tasks"]]
        self.assertEqual(len(listed), len(set(listed)), "a family is listed under two operations")
        self.assertEqual(len(hand), len(set(hand)), "a hand task is listed under two operations")
        self.assertEqual(set(listed), set(FAMILIES), "operations.json and vgen/families disagree")
        tasks = set(tasksets.hand_splits()["train"]) | set(tasksets.hand_splits()["heldout"])
        self.assertEqual(set(hand), tasks, "operations.json and splits.json disagree")
        for row in OPERATIONS.values():
            self.assertIn(row["split"], ("train", "eval", "val"))

    def test_no_operation_in_two_splits(self):
        used = {}
        for kind, name, op, split in members():
            self.assertEqual(split, OPERATIONS[op]["split"], f"{kind} {name} is used in {split}, its operation {op} "
                             f"belongs to {OPERATIONS[op]['split']}")
            used.setdefault(op, set()).add(split)
        for op, splits in used.items():
            self.assertEqual(len(splits), 1, f"operation {op} is computed in {sorted(splits)}")

    def test_family_flags_follow_the_table(self):
        for name, fam in FAMILIES.items():
            with self.subTest(family=name):
                self.assertEqual(fam.HELDOUT, SPLIT[name] != "train")

    def test_split_draws_only_its_operations(self):
        # Written out here rather than derived from operations.json, so a family moved between splits there (or a
        # family added) must be moved here too, deliberately.
        expected = {
            "train": {"bitcount", "compare", "counter", "crcstep", "fourphase", "handshake", "lfsr", "lifo", "lockarb",
                      "prienc", "pwm", "rrarb", "satarith", "shifter", "shiftreg", "syncfifo", "thermo", "traffic",
                      "vending", "zerocount"},
            "eval": {"absdiff", "debounce", "gray", "hamming", "randfsm", "seqdetect"},
            "val": {"bitfield", "constdiv", "oneshot"},
        }
        expected["eval-params"] = expected["train"]
        for split, fams in expected.items():
            with self.subTest(split=split):
                self.assertEqual(set(generate.eligible(split)), fams)
                self.assertEqual({f for f in fams if FAMILIES[f].HELDOUT}, set() if split in ("train", "eval-params")
                                 else fams, "a family's own HELDOUT flag")

    def test_no_priority_encoding_in_eval(self):
        # At 0b63d4ba the zerocount index modes computed the priority-encoder index inside the official eval.
        self.assertEqual(OPERATION["prienc"], OPERATION["zerocount"])
        self.assertEqual(OPERATIONS[OPERATION["prienc"]]["split"], "train")
        self.assertIn("priority_encoder8", OPERATIONS[OPERATION["prienc"]]["hand_tasks"])
        for split in ("eval", "val"):
            self.assertNotIn("zerocount", generate.eligible(split))
            self.assertNotIn("prienc", generate.eligible(split))

    def test_val_families_are_never_trained_and_never_official(self):
        val = generate.eligible("val")
        self.assertGreaterEqual(len(val), 2)
        held = tasksets.heldout_families()
        self.assertTrue(set(val) <= held, "build_offline_grpo refuses held-out families; val must be among them")
        self.assertFalse(set(val) & set(generate.eligible("eval")))
        self.assertIn("val", tasksets.EVAL_ROLES)
        self.assertNotIn("val", tasksets.TRAIN_ROLES)

    def test_hand_task_families_follow_their_split(self):
        held = tasksets.heldout_families()
        for t in tasksets.hand_splits()["heldout"]:
            self.assertIn(json.loads((ROOT / "tasks" / t / "meta.json").read_text())["family"], held)


if __name__ == "__main__":
    unittest.main()
