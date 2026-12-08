"""eval/run_eval.py checks its gate before it launches vLLM, pins the hub revision on the server command, and keeps
the answers it paid for. No server is started here: subprocess.Popen is replaced."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import isolation  # noqa: E402
from eval import paid_requests, run_eval  # noqa: E402
from tasksets import load_taskset  # noqa: E402

SLOTS = len(load_taskset("hand-heldout").tasks)
REAL_POPEN = subprocess.Popen


class Launched(Exception):
    """Raised by the fake Popen: the run got as far as launching vLLM."""


def run(args, verify, popen):
    stdout = io.StringIO()
    with patch.object(isolation, "verify_report", verify), patch.object(run_eval.subprocess, "Popen", popen), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
        return run_eval.main(args), stdout.getvalue()


class RunEvalGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "answers.jsonl"
        self.launches = []
        log = patch.dict(os.environ, {"HALO_RUNS_LOG": str(Path(tmp.name) / "RUNS.jsonl")})
        log.start()
        self.addCleanup(log.stop)

    def popen(self, command, *args, **kwargs):
        if command[0] != "vllm":  # the simulator check and the scorer run their tools for real
            return REAL_POPEN(command, *args, **kwargs)
        self.launches.append(command)
        raise Launched

    def args(self, *extra):
        return ["--model", "org/model", "--model-revision", "abc123", "--used-for", "debug", "--tasks",
                "hand-heldout", "--seed", "3", "--n", "1", "--max-requests", str(SLOTS), "--out", str(self.out),
                *extra]

    def test_a_failing_isolation_report_stops_before_any_launch(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict is fail")

        with self.assertRaisesRegex(SystemExit, "no passing isolation report"):
            run(self.args(), refuse, self.popen)
        self.assertEqual(self.launches, [])

    def test_a_request_guard_stops_before_any_launch(self):
        args = self.args()
        args[args.index("--max-requests") + 1] = str(SLOTS - 1)
        with self.assertRaisesRegex(SystemExit, "more than --max-requests"):
            run(args, lambda report, taskset: None, self.popen)
        self.assertEqual(self.launches, [])

    def test_the_server_is_pinned_to_the_hub_revision(self):
        with self.assertRaises(Launched):
            run(self.args(), lambda report, taskset: None, self.popen)
        [command] = self.launches
        self.assertEqual(command[command.index("--revision") + 1], "abc123")

    def test_a_local_checkpoint_is_launched_without_a_revision(self):
        with tempfile.TemporaryDirectory() as ckpt, self.assertRaises(Launched):
            args = self.args()
            args[1] = ckpt
            run(args, lambda report, taskset: None, self.popen)
        self.assertNotIn("--revision", self.launches[0])

    def test_serve_itself_refuses_without_a_passing_isolation_report(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        with patch.object(isolation, "verify_report", refuse), \
                patch.object(run_eval.subprocess, "Popen", self.popen), \
                self.assertRaisesRegex(SystemExit, "no passing isolation report"):
            with run_eval.serve("org/model", "abc123"):
                pass
        self.assertEqual(self.launches, [])

    def test_a_fully_answered_run_starts_no_server(self):
        def answer(base_url, payload, timeout):
            return json.dumps({"choices": [{"message": {"content": "no design"}, "finish_reason": "stop",
                                            "token_ids": [2]}], "prompt_token_ids": [1]}).encode()

        with patch.object(paid_requests, "post", answer):
            run(self.args("--base-url", "http://stub"), lambda report, taskset: None, self.popen)
        run(self.args(), lambda report, taskset: None, self.popen)
        self.assertEqual(self.launches, [])

    def test_check_only_runs_the_gate_and_serves_nothing(self):
        status, _ = run(self.args("--check-only"), lambda report, taskset: None, self.popen)
        self.assertEqual(status, 0)
        self.assertEqual(self.launches, [])
        self.assertFalse(self.out.exists())

    def test_the_task_set_must_be_named(self):
        args = self.args()
        i = args.index("--tasks")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            run(args[:i] + args[i + 2:], lambda report, taskset: None, self.popen)
        self.assertEqual(self.launches, [])

    def test_answers_are_kept_after_the_run(self):
        def answer(base_url, payload, timeout):
            return json.dumps({"choices": [{"message": {"content": "no design"}, "finish_reason": "stop"}],
                               "prompt_token_ids": [1], }
                              | {"choices": [{"message": {"content": "no design"}, "finish_reason": "stop",
                                              "token_ids": [2]}]}).encode()

        with patch.object(paid_requests, "post", answer):
            status, _ = run(self.args("--base-url", "http://stub"), lambda report, taskset: None, self.popen)
        self.assertEqual(len(self.out.read_text().splitlines()), SLOTS)
        self.assertTrue(Path(str(self.out) + ".settings.json").exists())
        self.assertEqual(self.launches, [])

    def test_the_default_answers_path_is_inside_the_entry(self):
        args = self.args()
        i = args.index("--out")
        with patch.object(run_eval, "ANSWERS_DIR", self.out.parent / "eval"), self.assertRaises(Launched):
            run(args[:i] + args[i + 2:], lambda report, taskset: None, self.popen)
        self.assertTrue((self.out.parent / "eval" / "hand-heldout-model-seed3.jsonl.settings.json").exists())


if __name__ == "__main__":
    unittest.main()
