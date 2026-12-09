#!/usr/bin/env python3
"""Repository invariants: split integrity, reproducible benches, extraction, admission and the training-row guards.
Run: python3 -m unittest discover -s tests -v"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build_offline_grpo  # noqa: E402
import score  # noqa: E402
from run_records import REVISION, record, write_run  # noqa: E402


def meta(task):
    return json.loads((ROOT / "tasks" / task / "meta.json").read_text())


class ConfigPaths(unittest.TestCase):
    def test_training_paths_are_relative_to_recipe_checkout(self):
        for config in (ROOT / "configs").glob("*.yaml"):
            with self.subTest(config=config.name):
                settings = config.read_text().splitlines()
                data = settings[settings.index("dataset:") + 1].split("#")[0].removeprefix("- ").strip()
                output = next(line.split()[1] for line in settings if line.startswith("output_dir:"))
                if config.name.startswith("sft-"):
                    # SFT runs on Modal from the Halo checkout root, outputs on the volume (render_gate.config_problems)
                    rows = {"v6": "v3full"}  # v6 retrained v3full's rows at another learning rate
                    name = next((f"lightning_sft_thinking_{rows.get(v, v)}.jsonl"
                                 for v in ("v2", "v3", "v4", "v3full", "v3gptoss", "v5", "v6")
                                 if config.name.endswith(f"-{v}.yaml")), "lightning_sft.jsonl")
                    self.assertEqual(Path(data), Path("competition", "verilog", "data", "train", name))
                    self.assertEqual(Path(output).parent, Path("/vol/runs"))
                    continue
                if config.name.endswith("-h200.yaml"):
                    # HF Jobs / Brev from the Halo checkout root: thinking-on groups shipped beside the config
                    self.assertEqual(Path(data), Path("competition", "verilog", "data", "grpo-r1", "train600.jsonl"))
                    self.assertTrue(Path(output).is_absolute())
                    continue
                subdir = "calibration" if "smoke" in config.name else "train"
                self.assertEqual(Path(data), Path("data", subdir, "lightning_offline_grpo.jsonl"))
                # outputs go to external scratch (tests/test_train_arms.py, Configs)
                self.assertEqual(Path(output).parent, Path("/scratch/halo-verilog/checkpoints"))


class Splits(unittest.TestCase):
    def test_disjoint_and_complete(self):
        s = json.loads((ROOT / "splits.json").read_text())
        tasks = {p.name for p in (ROOT / "tasks").iterdir() if p.is_dir()}
        self.assertFalse(set(s["train"]) & set(s["heldout"]))
        self.assertFalse((set(s["train"]) | set(s["heldout"])) & set(s["excluded"]))
        self.assertEqual(set(s["train"]) | set(s["heldout"]) | set(s["excluded"]), tasks)
        self.assertEqual(set(s["excluded"]), {"parity_tree16"})

    def test_families_never_cross(self):
        s = json.loads((ROOT / "splits.json").read_text())
        train_f = {meta(t)["family"] for t in s["train"]}
        held_f = {meta(t)["family"] for t in s["heldout"]}
        self.assertFalse(train_f & held_f, f"families in both splits: {train_f & held_f}")


class Benches(unittest.TestCase):
    def test_generation_is_reproducible(self):
        r = subprocess.run([sys.executable, str(ROOT / "gen_bench.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_ceiling_below_total(self):
        for d in (ROOT / "tasks").iterdir():
            m = meta(d.name)
            self.assertLess(m["constant_ceiling_checks"], m["checks"], d.name)


class Extraction(unittest.TestCase):
    def test_last_matching_fence_wins(self):
        ans = "```verilog\nmodule popcount8(); endmodule\n```\ntext\n```\nmodule popcount8(input x); endmodule\n```"
        code, how = score.extract_design(ans, "popcount8")
        self.assertEqual(how, "fence")
        self.assertIn("input x", code)

    def test_think_block_ignored(self):
        ans = "<think>```verilog\nmodule popcount8(input bad); endmodule\n```</think>no code here"
        self.assertEqual(score.extract_design(ans, "popcount8"), (None, "none"))

    def test_plain_text(self):
        ans = "Sure.\nmodule popcount8(input [7:0] x, output [3:0] n);\nendmodule\nDone."
        code, how = score.extract_design(ans, "popcount8")
        self.assertEqual(how, "plain")
        self.assertTrue(code.startswith("module popcount8") and code.rstrip().endswith("endmodule"))

    def test_unclosed_fence_recovered(self):
        ans = "```verilog\nmodule popcount8(input [7:0] x, output [3:0] n);\nendmodule\n"
        code, how = score.extract_design(ans, "popcount8")
        self.assertEqual(how, "plain")
        self.assertTrue(code.startswith("module popcount8"))

    def test_word_boundary(self):
        self.assertEqual(score.extract_design("module popcount8x(); endmodule", "popcount8")[0], None)


class Admission(unittest.TestCase):
    def test_comment_does_not_trip(self):
        self.assertEqual(score.admission_problems("// $display force\n/* $finish */ assign a = b;"), [])

    def test_system_task_and_force(self):
        p = score.admission_problems("initial $display(\"x\"); always @* force a = 1;")
        self.assertTrue(any("$display" in x for x in p) and any("force" in x for x in p))

    def test_allowed_functions(self):
        self.assertEqual(score.admission_problems("assign y = $signed(a) < $signed(b);"), [])


class Rewards(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(score.reward_for("compile_fail"), 0.0)
        self.assertEqual(score.reward_for("ran", 10, 10, 3), 1.0)
        self.assertEqual(score.reward_for("ran", 3, 10, 3), 0.05)
        self.assertEqual(score.reward_for("ran", 0, 10, 0), 0.05)
        r = score.reward_for("ran", 9, 10, 3)
        self.assertTrue(0.1 < r < 0.7)
        self.assertIsNone(score.reward_for("unscored"))

    def test_partial_is_monotone(self):
        vals = [score.reward_for("ran", k, 100, 20) for k in range(0, 101)]
        self.assertEqual(vals, sorted(vals))


class SimulatorFailures(unittest.TestCase):
    """A hang the reference does not reproduce is the design's fault (sim_fail, 0.0); one it does is unscored."""

    LOOP = ("module popcount8(input [7:0] x, output reg [3:0] n);\n  reg t = 1'b0;\n"
            "  always @(t or x) t <= ~t;\n  always @* n = {3'b0, t};\nendmodule\n")

    def test_design_caused_hang_scores_zero(self):
        old = os.environ.get("HALO_SIM_TIMEOUT")
        os.environ["HALO_SIM_TIMEOUT"] = "2"
        try:
            v = score.score("popcount8", self.LOOP)
        finally:
            if old is None:
                os.environ.pop("HALO_SIM_TIMEOUT")
            else:
                os.environ["HALO_SIM_TIMEOUT"] = old
        self.assertEqual((v["status"], v["reward"]), ("sim_fail", 0.0))

    def test_failure_the_reference_reproduces_is_unscored(self):
        real = score._compile_and_run
        score._compile_and_run = lambda d, meta, design: {"kind": "sim_crash", "reason": "vvp exited 139"}
        try:
            v = score.score("popcount8", (ROOT / "tasks/popcount8/ref.v").read_text())
        finally:
            score._compile_and_run = real
        self.assertEqual((v["status"], v["reward"]), ("unscored", None))


class ItemPaths(unittest.TestCase):
    """score.py takes an item directory as given (absolute or relative to the working directory), else tasks/<id>."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        shutil.copytree(ROOT / "tasks" / "popcount8", self.tmp / "items" / "popcount8")
        self.ref = (ROOT / "tasks" / "popcount8" / "ref.v").read_text()
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)

    def test_relative_item_path_scores(self):
        (self.tmp / "items" / "popcount8" / "ref.v").write_text("broken on purpose")  # the copy, not tasks/
        v = score.score("items/popcount8", self.ref)
        self.assertEqual((v["status"], v["reward"]), ("ran", 1.0))
        self.assertEqual(score.task_dir("items/popcount8"), Path("items/popcount8"))
        self.assertEqual(score.task_dir("popcount8"), ROOT / "tasks" / "popcount8")

    def test_edited_spec_is_unscored(self):
        spec = self.tmp / "items" / "popcount8" / "spec.md"
        spec.write_text(spec.read_text() + "\nAlso output the parity.\n")
        v = score.score(str(self.tmp / "items" / "popcount8"), self.ref)
        self.assertEqual((v["status"], v["reward"]), ("unscored", None))
        self.assertIn("spec.md", v["reason"])


def build_rows(lines, allow_fixture=False, keep_tied=True, tasks="hand-train", require_pass=False):
    """The guards' tests: partial-credit groups kept, so a group's rows show what the intake let through."""
    return build_offline_grpo.build(write_run(lines, tasks), allow_fixture, keep_tied=keep_tied, tasks=tasks,
                                    require_pass=require_pass, model_revision=REVISION)


class TrainingRowGuards(unittest.TestCase):
    def _build(self, lines, allow_fixture=False, tasks="hand-train"):
        rows, manifest, skipped, _, _ = build_rows(lines, allow_fixture, tasks=tasks)
        return rows, manifest, skipped

    def _c(self, task, text, source="model:test", cid="c"):
        return record(task, text, source, cid)

    def test_eval_role_set_refused(self):
        with self.assertRaisesRegex(SystemExit, "role hand-heldout"):
            self._build([self._c("popcount8", "x")], tasks="hand-heldout")

    def test_task_outside_the_set_refused(self):
        c = self._c("popcount8", "x")
        with self.assertRaisesRegex(SystemExit, "not in the task set"):
            self._build([{**c, "task": "no_such_task"}])

    def test_stale_or_foreign_prompt_refused(self):
        c = self._c("popcount8", "x")
        for bad in ({"spec_sha256": "0" * 64}, {"spec_sha256": None}, {"task_dir": "tasks/sat_add_u8"},
                    {"task_dir": None}):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                self._build([{**c, **bad}, self._c("popcount8", "y", cid="d")])

    def test_prompt_comes_from_the_task_dir(self):
        rows, _, _ = self._build([self._c("popcount8", "a", cid="a"), self._c("popcount8", "b", cid="b")])
        spec = (ROOT / "tasks" / "popcount8" / "spec.md").read_text().strip()
        self.assertTrue(rows[0]["prompt"][0]["content"].startswith(spec))
        self.assertEqual(rows[0]["task_id"], "popcount8")

    def test_heldout_refused(self):
        with self.assertRaises(SystemExit):
            self._build([self._c("gray_encode6", "x"), self._c("gray_encode6", "y")])

    def test_reference_copy_refused_from_non_model_source(self):
        ref = (ROOT / "tasks" / "popcount8" / "ref.v").read_text()
        disguised = "Here you go:\n```verilog\n// my own design\n" + ref.replace("  ", "    ") + "```"
        with self.assertRaises(SystemExit):
            self._build([self._c("popcount8", disguised, source="fixture:x"), self._c("popcount8", "nothing")],
                        allow_fixture=True)

    def test_model_completion_matching_reference_is_kept_and_flagged(self):
        ref = (ROOT / "tasks" / "popcount8" / "ref.v").read_text()
        rows, manifest, _ = self._build([self._c("popcount8", "```verilog\n" + ref + "```", cid="a"),
                                         self._c("popcount8", "nothing", cid="b")])
        self.assertEqual(rows[0]["rewards"], [1.0, 0.0])
        self.assertEqual(manifest[0]["matches_reference"], "popcount8")

    def test_tied_groups_dropped_by_default(self):
        lines = [self._c("popcount8", "nothing", cid="a"), self._c("popcount8", "still nothing", cid="b")]
        rows, _, _, groups, _ = build_offline_grpo.build(write_run(lines), False, model_revision=REVISION)
        self.assertEqual((len(rows), len(groups)), (0, 1))

    def test_reference_source_refused(self):
        with self.assertRaises(SystemExit):
            self._build([self._c("popcount8", "x", source="reference")])

    def test_fixture_needs_flag(self):
        with self.assertRaises(SystemExit):
            self._build([self._c("popcount8", "x", source="fixture:hand-written")])

    def test_truncated_dropped(self):
        a = self._c("popcount8", "module popcount8", cid="a")
        a["finish_reason"] = "length"
        rows, manifest, skipped = self._build([a, self._c("popcount8", "no", cid="b")])
        self.assertEqual(rows, [])
        self.assertEqual(manifest[0]["status"], "dropped_truncated")


if __name__ == "__main__":
    unittest.main()
