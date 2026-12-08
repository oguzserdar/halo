"""A run has one slot per task of an eval-role set and zero-based sample index, over the requested denominator."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval import eval_pass1
from eval.answers import SEED_DERIVATION, request_seed
from tasksets import load_taskset


class Accounting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "answers.jsonl"
        self.set = load_taskset("hand-heldout")
        self.tasks = self.set.ids
        self.settings = {
            "taskset": "hand-heldout",
            "role": "hand-heldout",
            "taskset_digest": self.set.digest,
            "tasks": self.tasks,
            "n": 2,
            "seed": 5,
            "seed_derivation": SEED_DERIVATION,
            "model": "m",
        }
        first = self.set.tasks[0]
        self.answer = {
            "task": first.id,
            "spec_sha256": first.spec_sha256,
            "sample_index": 0,
            "message": {"content": "answer"},
        }
        scorer = patch.object(eval_pass1.score, "score", return_value={"reward": 1.0, "status": "ran"})
        self.score = scorer.start()
        self.addCleanup(scorer.stop)

    def evaluate(self, *records):
        """Records get the request seed and source a sampler would write, unless they carry their own."""
        Path(str(self.path) + ".settings.json").write_text(json.dumps(self.settings))
        filled = []
        for rec in records:
            rec = dict(rec)
            if "request_seed" not in rec and isinstance(rec.get("task"), str) and type(rec.get("sample_index")) is int:
                rec["request_seed"] = request_seed(self.settings["seed"], rec["task"], rec["sample_index"])
            rec.setdefault("source", f"model:{self.settings['model']}")
            filled.append(rec)
        self.path.write_text("".join(json.dumps(rec) + "\n" for rec in filled))
        return eval_pass1.evaluate(self.path)

    def test_requires_the_recorded_eval_set_and_positive_integer_n(self):
        for key, values in (
            ("tasks", [self.tasks[:-1], self.tasks + self.tasks[:1], self.tasks[::-1]]),
            ("taskset", ["hand-train", "no/such/folder", None]),
            ("role", ["eval", "hand-train", None]),
            ("taskset_digest", ["0" * 64, None]),
            ("n", [0, -1, True, 2.0]),
            ("seed", [None, "5"]),
            ("seed_derivation", [None, "other"]),
            ("model", [None, ""]),
        ):
            for value in values:
                with self.subTest(key=key, value=value), patch.dict(self.settings, {key: value}):
                    with self.assertRaises(SystemExit):
                        self.evaluate()

    def test_hand_train_is_never_an_eval(self):
        train = load_taskset("hand-train")
        self.settings.update(taskset="hand-train", role="hand-train", taskset_digest=train.digest, tasks=train.ids)
        with self.assertRaisesRegex(SystemExit, "role hand-train"):
            self.evaluate()

    def test_records_must_carry_the_derived_seed_and_the_run_model(self):
        for bad in ({"request_seed": request_seed(6, self.answer["task"], 0)}, {"source": "model:other"},
                    {"source": "reference"}):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                self.evaluate({**self.answer, **bad})
        self.score.assert_not_called()

    def test_duplicate_passing_slot_is_invalid_even_if_another_slot_is_missing(self):
        with self.assertRaisesRegex(SystemExit, "duplicate"):
            self.evaluate(self.answer, self.answer)

    def test_invalid_record_identity_is_rejected_before_grading(self):
        no_index = self.answer.copy()
        del no_index["sample_index"]
        no_spec = self.answer.copy()
        del no_spec["spec_sha256"]
        train = load_taskset("hand-train").tasks[0]
        records = [
            no_index,
            no_spec,
            {**self.answer, "spec_sha256": "0" * 64},
            {**self.answer, "task": train.id, "spec_sha256": train.spec_sha256},
            {**self.answer, "task": "unknown"},
        ]
        records.extend({**self.answer, "sample_index": i} for i in (-1, 2, True, 0.0, "0", None))
        for record in records:
            with self.subTest(record=record), self.assertRaises(SystemExit):
                self.evaluate(record)
        self.score.assert_not_called()

    def test_sparse_unordered_returns_still_use_every_requested_slot(self):
        second = {**self.answer, "sample_index": 1}
        other = self.set.tasks[1]
        truncated = {**second, "task": other.id, "spec_sha256": other.spec_sha256, "finish_reason": "length"}
        _, _, per_task, expected, got = self.evaluate(truncated, second, self.answer)
        totals = eval_pass1.totals(per_task)
        self.assertEqual((totals["pass"], totals["simulated"], totals["compiled"], totals["truncated"]), (2, 2, 2, 1))
        self.assertEqual((expected, expected - got), (len(self.tasks) * 2, len(self.tasks) * 2 - 3))
        self.assertEqual(totals["missing"], expected - got)
        self.assertEqual(self.score.call_args.args[0], self.set.tasks[0].dir)

    def test_truncation_rate_is_flagged_at_one_percent(self):
        self.assertIn("TRUNCATION >= 1%", eval_pass1._truncation("hamming", {"truncated": 1, "attempted": 100}))
        self.assertIn("1.00%", eval_pass1._truncation("hamming", {"truncated": 1, "attempted": 100}))
        self.assertNotIn("TRUNCATION", eval_pass1._truncation("overall", {"truncated": 1, "attempted": 101}))

    def test_compiled_counts_sim_fail_but_simulated_does_not(self):
        verdicts = [{"reward": 0.0, "status": "sim_fail"}, {"reward": 0.0, "status": "compile_fail"}]
        self.score.side_effect = verdicts
        _, _, per_task, _, _ = self.evaluate(self.answer, {**self.answer, "sample_index": 1})
        totals = eval_pass1.totals(per_task)
        self.assertEqual((totals["pass"], totals["compiled"], totals["simulated"]), (0, 1, 0))


    def test_unscored_or_missing_samples_make_the_eval_fail(self):
        self.settings["n"] = 1
        every = [{**self.answer, "task": t.id, "spec_sha256": t.spec_sha256} for t in self.set.tasks]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HALO_RUNS_LOG": f"{tmp}/RUNS.jsonl"}), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.evaluate(*every)
            self.assertEqual(eval_pass1.main(["--used-for", "debug", str(self.path)]), 0)
            self.score.return_value = {"reward": None, "status": "unscored"}
            self.assertEqual(eval_pass1.main(["--used-for", "debug", str(self.path)]), 1)
            self.score.return_value = {"reward": 1.0, "status": "ran"}
            self.evaluate(*every[1:])
            self.assertEqual(eval_pass1.main(["--used-for", "debug", str(self.path)]), 1)
            self.assertEqual(len(Path(tmp, "RUNS.jsonl").read_text().splitlines()), 4)  # header and three runs

if __name__ == "__main__":
    unittest.main()
