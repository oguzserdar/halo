"""verify_row_passes.py: every row's own answer is re-scored; a failing answer or a prompt of another task fails."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from fixtures.make_fixture import F  # noqa: E402
from prompts import task_messages  # noqa: E402
from tasksets import load_taskset  # noqa: E402

PC = "popcount8"


def row(task, answer):
    t = load_taskset("hand-train").get(task)
    return {"prompt": task_messages(t) + [{"role": "assistant", "content": f"<think>\nplan\n</think>\n\n{answer}"}]}


class VerifyRowPasses(unittest.TestCase):
    def run_on(self, rows, tasks, origins=None, cids=None, caps=(), sources=None, repairs=()):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "r.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            (d / "m.json").write_text(json.dumps({"summary": {"taskset": "hand-train", "thinking": True},
                                                  "repairs": list(repairs),
                                                  "rows": [{"row": i, "task": t,
                                                            "origin": (origins or ["base"] * len(tasks))[i],
                                                            "source": (sources or ["model:x"] * len(tasks))[i],
                                                            "completion_id": (cids or [f"c{i}" for i in
                                                                                       range(len(tasks))])[i]}
                                                           for i, t in enumerate(tasks)]}))
            (d / "unsolved.json").write_text(json.dumps({"tasks": [PC]}))
            caps = [str(d / "unsolved.json") if c == "UNSOLVED" else c for c in caps]
            out = subprocess.run([sys.executable, "verify_row_passes.py", "--rows", d / "r.jsonl", "--manifest",
                                  d / "m.json", "--out", d / "p.json", "--workers", "2", *caps], cwd=ROOT,
                                 capture_output=True, text=True)
            return out.returncode, json.loads((d / "p.json").read_text())

    def test_passing_rows_pass(self):
        code, report = self.run_on([row(PC, F[PC]["right"])], [PC])
        self.assertEqual((code, report["failures"], report["scored"]), (0, [], 1))

    def test_a_failing_answer_fails(self):
        code, report = self.run_on([row(PC, F[PC]["right"]), row(PC, F[PC]["wrong"])], [PC, PC])
        self.assertEqual(code, 1)
        self.assertEqual([f["row"] for f in report["failures"]], [1])

    def test_a_row_whose_prompt_is_another_task_fails(self):
        other = next(t for t in load_taskset("hand-train").ids if t != PC)
        code, report = self.run_on([row(PC, F[PC]["right"])], [other])
        self.assertEqual(code, 1)
        self.assertIn("prompt", report["failures"][0]["why"])


    def test_one_row_per_completion(self):
        code, report = self.run_on([row(PC, F[PC]["right"])] * 2, [PC, PC], cids=["c0", "c0"])
        self.assertEqual((code, [f["row"] for f in report["failures"]]), (1, [1]))

    def test_the_per_question_caps(self):
        rows, caps = [row(PC, F[PC]["right"])] * 4, ["--max-base-per-question", "2", "--max-teacher-per-question", "1"]
        code, report = self.run_on(rows[:3], [PC] * 3, origins=["base", "base-nebius", "repaired"], caps=caps)
        self.assertEqual((code, report["caps"]), (0, {"base": 2, "teacher": 1}))
        dropped = [{"task": PC, "outcome": "dropped_over_max_trace_tokens", "verdict_after": {"reward": 1.0}}]
        code, report = self.run_on(rows[:1], [PC], origins=["teacher"], caps=caps, repairs=dropped)
        self.assertEqual(code, 0)  # a repair does not count as Lightning's own pass (owner, 7 Dec)
        code, report = self.run_on(rows[:2], [PC] * 2, origins=["repaired", "teacher"], caps=caps)
        self.assertEqual(code, 0)  # a repair row beside one teacher row
        code, report = self.run_on(rows[:2], [PC] * 2, origins=["base-nebius", "teacher"], caps=caps)
        self.assertEqual((code, [f["row"] for f in report["failures"]]), (1, [1]))  # Lightning's own pass: no teacher
        code, report = self.run_on(rows[:3], [PC] * 3, origins=["base", "base-nebius", "base"], caps=caps)
        self.assertEqual((code, [f["row"] for f in report["failures"]]), (1, [2]))
        code, report = self.run_on(rows[:2], [PC] * 2, origins=["teacher", "teacher"], caps=caps)
        self.assertEqual((code, [f["row"] for f in report["failures"]]), (1, [1]))

    def test_teacher_rows_only_from_the_fallback_model_on_unsolved_questions(self):
        other = next(t for t in load_taskset("hand-train").ids if t != PC)
        flags = ["--teacher-model", "openai/gpt-oss-120b", "--teacher-tasks", "UNSOLVED"]
        gpt = "model:openai/gpt-oss-120b"
        code, report = self.run_on([row(PC, F[PC]["right"])], [PC], origins=["teacher"], sources=[gpt], caps=flags)
        self.assertEqual((code, report["teacher"]["model"], report["teacher"]["tasks"]), (0, "openai/gpt-oss-120b", 1))
        code, report = self.run_on([row(PC, F[PC]["right"])], [PC], origins=["teacher"], sources=["model:kimi"],
                                   caps=flags)
        self.assertEqual(code, 1)
        if other in F:
            code, report = self.run_on([row(other, F[other]["right"])], [other], origins=["teacher"], sources=[gpt],
                                       caps=flags)
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
