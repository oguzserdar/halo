"""The two teacher bake-offs against a local stub server: the gate before any request, one POST per request, a cap
that counts requests in flight, an unknown cost that stops the run, answers written before scoring, and a resume
that appends. No real API is contacted.

    VERILOG_DIR=<competition/verilog checkout with eval/paid_requests.py> python3 -m unittest test_bakeoff
"""

import contextlib
import dataclasses
import io
import json
import shutil
import os
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import bakeoff  # noqa: E402
import nebius_bakeoff  # noqa: E402
import teacher_quote  # noqa: E402
import isolation  # noqa: E402

MODEL = "google/gemma-4-31b-it"
ANSWER = "```verilog\nmodule x(); endmodule\n```"


class Stub(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.gets.append(self.path)
        prices = {"data": [{"id": m, "pricing": {"prompt": "0.000001", "completion": "0.000002"}}
                           for m in nebius_bakeoff.MODELS]}
        self.reply(200, json.dumps(prices).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        server = self.server
        with server.lock:
            server.posts.append(body)
            server.inflight += 1
            server.peak = max(server.peak, server.inflight)
            number = len(server.posts)
        time.sleep(server.delay)
        status, out = server.answer(number, body)
        with server.lock:
            server.inflight -= 1
        self.reply(status, out)

    def reply(self, status, out: bytes):
        self.send_response(status)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


def completion(cost=0.001, usage=None):
    return 200, json.dumps({"choices": [{"message": {"content": ANSWER}, "finish_reason": "stop"}],
                            "usage": usage if usage is not None else {"prompt_tokens": 10, "completion_tokens": 20,
                                                                      "cost": cost}}).encode()


class BakeoffCase(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        self.server.posts, self.server.gets = [], []
        self.server.lock, self.server.inflight, self.server.peak = threading.Lock(), 0, 0
        self.server.delay = 0.0
        self.server.answer = lambda number, body: completion()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "out"
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        for mock in (patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key", "NEBIUS_API_KEY": "test-key"}),
                     patch.object(isolation, "verify_report", lambda report, taskset: None),
                     patch.object(bakeoff, "API", self.url + "/v1/chat/completions"),
                     patch.object(nebius_bakeoff, "BASE_URL", self.url + "/v1")):
            mock.start()
            self.addCleanup(mock.stop)
        self.answers = self.out / (MODEL.replace("/", "_") + ".jsonl")

    def run_openrouter(self, *extra, only=MODEL):
        args = ["--tasks", "hand-train", "--out", str(self.out), "--questions", "3", "--answers", "2",
                "--only", only, *map(str, extra)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                bakeoff.main(args)
            except SystemExit as e:
                return e.code
        return 0

    def worst_case(self) -> float:
        teacher = next(t for t in bakeoff.TEACHERS if t["model"] == MODEL)
        os.chdir(bakeoff.VERILOG)
        questions = bakeoff.pick_questions(bakeoff.load_taskset("hand-train").tasks, 3, 20261204)
        return max(bakeoff.worst_case_usd(bakeoff.task_messages(q), bakeoff.MAX_TOKENS, teacher["price"][0] / 1e6,
                                          teacher["price"][1] / 1e6) for q in questions)

    def verdicts(self) -> list[dict]:
        return [json.loads(line) for line in Path(f"{self.answers}.verdicts.jsonl").read_text().splitlines()]

    def ledger(self) -> list[dict]:
        return [json.loads(line) for line in Path(f"{self.answers}.ledger.jsonl").read_text().splitlines()]

    def ranking(self) -> dict:
        return json.loads((self.out / "ranking.json").read_text())[0]


class OpenRouter(BakeoffCase):
    def test_a_failing_isolation_report_refuses_before_any_request(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        with patch.object(isolation, "verify_report", refuse):
            self.assertIn("isolation", str(self.run_openrouter("--cap-usd", 100)))
        self.assertEqual(self.server.posts, [])

    def test_a_missing_scorer_refuses_before_any_request(self):
        with patch.object(bakeoff.score, "require_simulator", side_effect=SystemExit("iverilog missing")):
            self.assertIn("iverilog", str(self.run_openrouter("--cap-usd", 100)))
        self.assertEqual(self.server.posts, [])

    def test_the_answer_is_on_disk_when_scoring_fails(self):
        with patch.object(bakeoff.score, "score", side_effect=RuntimeError("simulator crashed")):
            self.assertEqual(self.run_openrouter("--cap-usd", 100), 0)
        self.assertEqual(len(self.answers.read_text().splitlines()), 6)
        self.assertEqual({v["verdict"]["status"] for v in self.verdicts()}, {"score_error"})

    def test_every_returned_body_is_kept_raw_even_when_unusable(self):
        self.server.answer = lambda number, body: (200, b'{"choices": [{"message": {}}], "usage": "x"}')
        self.assertNotEqual(self.run_openrouter("--cap-usd", 100, "--concurrency", 1), 0)
        raw = [json.loads(line) for line in Path(f"{self.answers}.raw.jsonl").read_text().splitlines()]
        self.assertEqual(len(raw), 3)
        self.assertEqual(raw[0]["raw"], '{"choices": [{"message": {}}], "usage": "x"}')

    def test_a_missing_cost_is_charged_its_worst_case_and_stops_the_run(self):
        self.server.answer = lambda number, body: completion(usage={"prompt_tokens": 10, "completion_tokens": 20})
        status = self.run_openrouter("--cap-usd", 100, "--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1, "no request starts after an answer without a cost")
        [intent, settled] = self.ledger()
        self.assertEqual((settled["cost_known"], settled["charged"]), (False, intent["worst"]))
        self.assertEqual(self.ranking()["cost_usd"], round(intent["worst"], 4))

    def test_an_unknown_cost_stops_every_later_teacher(self):
        self.server.answer = lambda number, body: completion(usage={"prompt_tokens": 10, "completion_tokens": 20})
        both = f"{MODEL},z-ai/glm-5.3"
        self.assertIn("incomplete", str(self.run_openrouter("--cap-usd", 100, "--concurrency", 1, only=both)))
        self.assertEqual(len(self.server.posts), 1)

    def test_a_request_sent_but_never_settled_stays_outstanding_and_is_not_bought_again(self):
        worst = self.worst_case()
        self.assertEqual(self.run_openrouter("--cap-usd", 100, "--concurrency", 1), 0)
        ledger = Path(f"{self.answers}.ledger.jsonl")
        lines = ledger.read_text().splitlines()
        # the process died after the last answer was saved but before its charge: drop the settlement
        ledger.write_text("\n".join(lines[:-1]) + "\n")
        answers_lines = self.answers.read_text().splitlines()
        # and an earlier request died after its intent, before anything came back
        self.answers.write_text("\n".join(answers_lines[:-2] + answers_lines[-1:]) + "\n")
        ledger.write_text("\n".join(lines[:-3] + lines[-2:-1]) + "\n")
        sent = len(self.server.posts)
        self.assertIn("incomplete", str(self.run_openrouter("--cap-usd", 100, "--concurrency", 1)))
        self.assertEqual(len(self.server.posts), sent, "an outstanding slot is never bought again")
        ranking = self.ranking()
        self.assertEqual(len(ranking["outstanding_requests"]), 2)
        self.assertGreater(ranking["cost_usd"], 2 * worst * 0.9, "outstanding requests count at their worst case")

    def test_the_cap_counts_requests_in_flight_at_their_worst_case(self):
        worst = self.worst_case()
        self.server.delay = 0.2
        self.server.answer = lambda number, body: completion(cost=0.0)
        self.run_openrouter("--cap-usd", 2.5 * worst, "--concurrency", 8)
        self.assertLessEqual(self.server.peak, 2)
        self.assertEqual(len(self.server.posts), 6, "billed cost is tiny, so every request runs, two at a time")

    def test_concurrency_is_bounded(self):
        self.server.delay = 0.1
        self.run_openrouter("--cap-usd", 100, "--concurrency", 2)
        self.assertLessEqual(self.server.peak, 2)
        self.assertEqual(len(self.server.posts), 6)

    def test_a_refused_request_is_one_post_and_a_rerun_appends(self):
        self.server.answer = lambda number, body: (429, b"rate limited") if number in (2, 3) else completion()
        self.assertNotEqual(self.run_openrouter("--cap-usd", 100, "--concurrency", 1), 0)
        self.assertEqual(len(self.server.posts), 6, "two failures, each sent once, below --max-errors")
        before = self.answers.read_bytes()
        self.assertEqual(len(before.splitlines()), 4)
        self.server.answer = lambda number, body: completion()
        self.assertEqual(self.run_openrouter("--cap-usd", 100, "--concurrency", 1), 0)
        self.assertEqual(len(self.server.posts), 8, "only the two failed slots are asked again")
        self.assertTrue(self.answers.read_bytes().startswith(before), "answers already paid for are kept")
        ranking = self.ranking()
        self.assertEqual((ranking["answered"], ranking["failed_attempts"]), (6, 2))
        self.assertLess(ranking["cost_usd"], self.worst_case(), "a refused request is charged nothing")

    def test_a_request_that_may_have_been_billed_is_never_bought_again(self):
        unusable = (200, b'{"choices": []}')
        failures = {2: (500, b"upstream error"), 3: unusable}
        self.server.answer = lambda number, body: failures.get(number) or completion()
        self.assertIn("incomplete", str(self.run_openrouter("--cap-usd", 100, "--concurrency", 1)))
        sent = len(self.server.posts)
        self.server.answer = lambda number, body: completion()
        self.assertIn("incomplete", str(self.run_openrouter("--cap-usd", 100, "--concurrency", 1)))
        self.assertEqual(len(self.server.posts), sent, "a 5xx or an unusable body is not resent")
        ranking = self.ranking()
        self.assertEqual(len(ranking["paid_unanswered"]), 2)
        self.assertGreater(ranking["cost_usd"], 2 * self.worst_case() * 0.9, "both stay charged at worst case")

    def test_the_unknown_cost_stop_survives_a_restart(self):
        self.server.answer = lambda number, body: completion(usage={"prompt_tokens": 10, "completion_tokens": 20})
        self.run_openrouter("--cap-usd", 100, "--concurrency", 1)
        self.server.answer = lambda number, body: completion()
        both = f"{MODEL},z-ai/glm-5.3"
        for only in (MODEL, "z-ai/glm-5.3", both):
            with self.subTest(only=only):
                self.assertIn("without a cost", str(self.run_openrouter("--cap-usd", 100, only=only)))
        self.assertEqual(len(self.server.posts), 1)

    def test_a_run_folder_without_a_ledger_is_refused(self):
        self.out.mkdir(parents=True)
        self.answers.write_text(json.dumps({"task": "x", "sample_index": 0}) + "\n")
        self.assertIn("before the spend ledger", str(self.run_openrouter("--cap-usd", 100)))
        self.assertEqual(self.server.posts, [])

    def test_spend_recorded_earlier_counts_against_the_cap(self):
        worst = self.worst_case()
        self.server.answer = lambda number, body: (500, b"overloaded")
        self.run_openrouter("--cap-usd", 100, "--concurrency", 1)
        self.assertEqual(len(self.server.posts), 3, "three failures stop the model")
        self.server.answer = lambda number, body: completion(cost=0.0)
        self.run_openrouter("--cap-usd", 3.5 * worst, "--concurrency", 1)
        self.assertEqual(len(self.server.posts), 3, "the earlier spend already fills the cap")

    def test_a_settlement_without_a_charge_is_never_counted_as_zero(self):
        self.run_openrouter("--cap-usd", 100)
        ledger = Path(f"{self.answers}.ledger.jsonl")
        entries = self.ledger()
        settled = next(e for e in entries if "charged" in e)
        settled["charged"] = None
        ledger.write_text("".join(json.dumps(e) + "\n" for e in entries))
        sent = len(self.server.posts)
        self.assertIn("spend is unknown", str(self.run_openrouter("--cap-usd", 100)))
        self.assertEqual(len(self.server.posts), sent)


class Nebius(BakeoffCase):
    def run_nebius(self, *extra):
        args = ["--tasks", "hand-train", "--out", str(self.out), "--questions", "2", "--answers", "1",
                *map(str, extra)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                nebius_bakeoff.main(args)
                status = 0
            except SystemExit as e:
                status = e.code
        summary = self.out / "summary.json"
        return status, json.loads(summary.read_text()) if summary.exists() else None

    def test_a_failing_isolation_report_refuses_before_any_request(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        with patch.object(isolation, "verify_report", refuse):
            status, _ = self.run_nebius("--cap-usd", 100)
        self.assertIn("isolation", str(status))
        self.assertEqual((self.server.posts, self.server.gets), ([], []), "not even the price list is fetched")

    def test_a_rerun_appends_and_asks_only_for_failed_slots(self):
        self.server.answer = lambda number, body: (429, b"rate limited") if number == 1 else completion()
        self.run_nebius("--cap-usd", 100)
        first = self.out / (nebius_bakeoff.MODELS[0].replace("/", "_") + ".jsonl")
        before = {m: (self.out / (m.replace("/", "_") + ".jsonl")).read_bytes() for m in nebius_bakeoff.MODELS}
        sent = len(self.server.posts)
        answered = sum(len(old.splitlines()) for old in before.values())
        self.server.answer = lambda number, body: completion()
        status, _ = self.run_nebius("--cap-usd", 100)
        self.assertEqual(status, 0)
        self.assertEqual(len(self.server.posts) - sent, 2 * len(nebius_bakeoff.MODELS) - answered,
                         "only the slots without an answer are asked")
        for m, old in before.items():
            self.assertTrue((self.out / (m.replace("/", "_") + ".jsonl")).read_bytes().startswith(old))
        self.assertEqual(len(first.read_text().splitlines()), 2)

    def test_a_response_without_token_counts_stops_every_model(self):
        self.server.delay = 0.05
        self.server.answer = lambda number, body: completion(usage={})
        status, summary = self.run_nebius("--cap-usd", 100)
        self.assertIn("incomplete", str(status))
        self.assertLessEqual(len(self.server.posts), nebius_bakeoff.CONCURRENCY)
        self.assertIn("no cost", summary["stopped_early"])
        self.assertGreater(summary["total_usd"], 0.0)

    def test_costs_come_from_usage_and_every_slot_is_answered(self):
        status, summary = self.run_nebius("--cap-usd", 100)
        self.assertEqual(status, 0)
        self.assertEqual(len(self.server.posts), 2 * len(nebius_bakeoff.MODELS))
        self.assertIsNone(summary["stopped_early"])
        self.assertAlmostEqual(summary["total_usd"], round(len(self.server.posts) * (10e-6 + 40e-6), 4))


    def thinking_reply(self, reasoning="think " * 50, completion_tokens=120, details=None, content=ANSWER,
                       finish_reason="stop", extra=None):
        usage = {"prompt_tokens": 10, "completion_tokens": completion_tokens}
        if details is not None:
            usage["completion_tokens_details"] = details
        message = {"content": content, "reasoning_content": reasoning, **(extra or {})}
        return lambda number, body: (200, json.dumps({
            "choices": [{"message": message, "finish_reason": finish_reason}], "usage": usage}).encode())

    THINKING = ("--models", nebius_bakeoff.MODELS[0], "--thinking", "on", "--reasoning-effort", "high",
                "--max-tokens", "4096", "--temperature", "1.0", "--top-p", "0.95")

    def run_thinking(self, questions=1, cap=100):
        """One thinking-on run; (exit status, summary, stdout)."""
        args = ["--tasks", "hand-train", "--out", str(self.out), "--questions", str(questions), "--answers", "1",
                "--cap-usd", str(cap), *self.THINKING]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                nebius_bakeoff.main(args)
                status = 0
            except SystemExit as e:
                status = e.code
        summary = self.out / "summary.json"
        return status, json.loads(summary.read_text()) if summary.exists() else None, out.getvalue()

    def kimi_ledger(self) -> list[dict]:
        path = self.out / (nebius_bakeoff.MODELS[0].replace("/", "_") + ".jsonl.ledger.jsonl")
        return [json.loads(line) for line in path.read_text().splitlines()]

    def test_thinking_on_sends_the_effort_keeps_the_reasoning_and_bills_reasoning_tokens(self):
        self.server.answer = self.thinking_reply(details={"reasoning_tokens": 100})
        model = nebius_bakeoff.MODELS[0]
        status, summary = self.run_nebius("--cap-usd", 100, "--models", model, "--thinking", "on",
                                          "--reasoning-effort", "high", "--max-tokens", 4096, "--temperature", 1.0, "--top-p", 0.95)
        self.assertEqual(status, 0)
        self.assertEqual({(b["reasoning_effort"], b["max_tokens"], b["temperature"], b["top_p"],
                           "chat_template_kwargs" in b) for b in self.server.posts}, {("high", 4096, 1.0, 0.95, False)})
        answers = self.out / (model.replace("/", "_") + ".jsonl")
        records = [json.loads(line) for line in answers.read_text().splitlines()]
        self.assertEqual({r["message"]["reasoning_content"] for r in records}, {"think " * 50})
        self.assertTrue(all("reasoning_content" in line for line in Path(f"{answers}.raw.jsonl").read_text().splitlines()))
        self.assertAlmostEqual(summary["total_usd"], round(2 * (10e-6 + 120 * 2e-6), 4),
                               msg="reasoning tokens are inside completion_tokens: billed once")
        self.assertEqual(json.loads(Path(f"{answers}.settings.json").read_text())["reasoning_effort"], "high")

    def test_thinking_on_stops_when_max_tokens_does_not_bound_the_answer(self):
        for reply, pattern in ((self.thinking_reply(completion_tokens=5000, details={"reasoning_tokens": 0}),
                                "max_tokens"),
                               (self.thinking_reply(reasoning="x" * 7000, completion_tokens=1000,
                                                    details={"reasoning_tokens": 0}), "characters")):
            with self.subTest(pattern=pattern):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                self.server.delay = 0.05
                self.server.answer = reply
                out = io.StringIO()
                with patch("sys.stdout", out):
                    args = ["--tasks", "hand-train", "--out", str(self.out), "--questions", "8", "--answers", "1",
                            "--cap-usd", "100", "--models", nebius_bakeoff.MODELS[0], "--thinking", "on",
                            "--reasoning-effort", "max", "--max-tokens", "4096", "--temperature", "1.0", "--top-p", "0.95"]
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(SystemExit, "incomplete"):
                        nebius_bakeoff.main(args)
                self.assertIn("stopping:", out.getvalue())
                summary = json.loads((self.out / "summary.json").read_text())
                self.assertIn("did not bound", summary["stopped_early"])
                self.assertIn(pattern, summary["stopped_early"])
                self.assertLessEqual(len(self.server.posts), nebius_bakeoff.CONCURRENCY,
                                     "nothing new is sent after the first such answer")

    def test_thinking_flags_go_together(self):
        for extra in (["--thinking", "on", "--max-tokens", "4096"], ["--thinking", "on", "--reasoning-effort", "max"],
                      ["--max-tokens", "4096"], ["--reasoning-effort", "high"], ["--temperature", "1.0"],
                      ["--thinking", "on", "--reasoning-effort", "max", "--max-tokens", "4096", "--temperature", "1.0"]):
            with self.subTest(extra=extra):
                status, _ = self.run_nebius("--cap-usd", 100, *extra)
                self.assertIn("--", str(status))
        self.assertEqual((self.server.posts, self.server.gets), ([], []))

    def test_thinking_off_is_unchanged(self):
        status, _ = self.run_nebius("--cap-usd", 100, "--models", nebius_bakeoff.MODELS[0])
        self.assertEqual(status, 0)
        self.assertEqual({(b["reasoning_effort"], b["max_tokens"]) for b in self.server.posts}, {("none", 2048)})

    # Astra P1 (astra-think.md): reasoning tokens the usage does not report are charged at max_tokens and stop the run.
    def test_thinking_on_without_reported_reasoning_tokens_is_charged_its_worst_case_and_stops(self):
        for details in (None, {}, {"reasoning_tokens": None}):
            with self.subTest(details=details):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                self.server.answer = self.thinking_reply(details=details)
                status, summary, _ = self.run_thinking(questions=1)
                self.assertIn("incomplete", str(status))
                self.assertIn("reasoning_tokens", summary["stopped_early"])
                settled = [e for e in self.kimi_ledger() if "charged" in e]
                worst = next(e["worst"] for e in self.kimi_ledger() if "intent" in e)
                self.assertEqual(len(settled), 1)
                self.assertGreaterEqual(settled[0]["charged"], worst, "charged at least the max_tokens worst case")
                self.assertGreaterEqual(summary["total_usd"], round(worst, 4))

    def test_gpt_oss_without_a_details_block_bills_completion_tokens_still_bounded(self):
        gptoss = ("--models", "openai/gpt-oss-120b", *self.THINKING[2:])

        def run():
            shutil.rmtree(self.out, ignore_errors=True)
            self.server.posts.clear()
            with patch.object(self, "THINKING", gptoss):
                return self.run_thinking(questions=1)

        self.server.answer = self.thinking_reply(details=None)  # Nebius sends no completion_tokens_details
        status, summary, _ = run()
        self.assertEqual(status, 0)
        self.assertIsNone(summary["stopped_early"])
        self.assertAlmostEqual(summary["total_usd"], round(10 * 1e-6 + 120 * 2e-6, 4))
        for details, pattern in (({}, "reasoning_tokens"), ({"reasoning_tokens": 500}, "reasoning_tokens")):
            with self.subTest(details=details):  # a details block present but unusable still stops
                self.server.answer = self.thinking_reply(details=details)
                status, summary, _ = run()
                self.assertIn(pattern, summary["stopped_early"])
        self.server.answer = self.thinking_reply(reasoning="x" * 2000, completion_tokens=100, details=None)
        status, summary, _ = run()
        self.assertIn("characters", summary["stopped_early"])  # the chars-per-token bound still applies
        self.server.answer = self.thinking_reply(completion_tokens=5000, details=None)
        status, summary, _ = run()
        self.assertIn("max_tokens", summary["stopped_early"])

    def test_thinking_on_structured_reasoning_counts_its_characters(self):
        self.server.answer = self.thinking_reply(reasoning=[{"type": "text", "text": "x" * 7000}],
                                                 completion_tokens=1000, details={"reasoning_tokens": 0})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertIn("incomplete", str(status))
        self.assertIn("characters", summary["stopped_early"])

    def test_thinking_on_answer_without_reasoning_text_stops_the_run(self):
        self.server.delay = 0.05
        for reasoning in ("", None, "   "):
            with self.subTest(reasoning=reasoning):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                self.server.answer = self.thinking_reply(reasoning=reasoning, details={"reasoning_tokens": 100})
                status, summary, _ = self.run_thinking(questions=8)
                self.assertIn("incomplete", str(status))
                self.assertIn("no reasoning", summary["stopped_early"])
                self.assertLessEqual(len(self.server.posts), nebius_bakeoff.CONCURRENCY)
        # reasoning inside the content, closed by </think>, is reasoning text
        shutil.rmtree(self.out, ignore_errors=True)
        self.server.answer = self.thinking_reply(reasoning=None, content="plan </think>" + ANSWER,
                                                 details={"reasoning_tokens": 100})
        status, _, _ = self.run_thinking(questions=1)
        self.assertEqual(status, 0)

    def test_a_billing_stop_is_kept_in_the_ledger_and_a_rerun_refuses_until_the_owner_clears_it(self):
        good = self.thinking_reply(details={"reasoning_tokens": 100})
        stops = {"max_tokens": self.thinking_reply(completion_tokens=5000, details={"reasoning_tokens": 0}),
                 "characters": self.thinking_reply(reasoning="x" * 7000, completion_tokens=1000,
                                                   details={"reasoning_tokens": 0}),
                 "reasoning_tokens": self.thinking_reply(details=None),
                 "no cost": lambda number, body: completion(usage={}),
                 "no reasoning": self.thinking_reply(reasoning="", details={"reasoning_tokens": 100})}
        for reason, reply in stops.items():
            with self.subTest(reason=reason):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                self.server.answer = reply
                with patch.object(nebius_bakeoff, "CONCURRENCY", 1):
                    status, summary, _ = self.run_thinking(questions=2)
                self.assertIn("incomplete", str(status))
                self.assertEqual(len(self.server.posts), 1, "nothing is sent after the stop")
                self.assertTrue(summary["stopped_early"])
                stop_lines = [e for e in self.kimi_ledger() if "stop" in e]
                self.assertEqual(len(stop_lines), 1, self.kimi_ledger())
                self.server.answer = good
                self.server.posts.clear()
                status, _, _ = self.run_thinking(questions=2)
                self.assertIn("stop", str(status))
                self.assertIn("clear_stop", str(status), "the refusal says how the owner clears it")
                self.assertEqual(self.server.posts, [], "a rerun buys nothing while the stop stands")
                ledger = self.out / (nebius_bakeoff.MODELS[0].replace("/", "_") + ".jsonl.ledger.jsonl")
                with ledger.open("a") as f:  # the owner's hand edit
                    f.write(json.dumps({"clear_stop": stop_lines[0]["slot"], "note": "owner: checked the bill"}) + "\n")
                status, _, _ = self.run_thinking(questions=2)
                self.assertEqual(status, 0)
                self.assertEqual(len(self.server.posts), 1, "only the unanswered slot is bought after the clear")

    def test_empty_reasoning_parts_or_an_empty_think_block_are_no_reasoning(self):
        for reasoning, content in (([{"type": "text", "text": ""}], ANSWER), (None, "<think>\n</think>" + ANSWER)):
            with self.subTest(reasoning=reasoning, content=content):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.answer = self.thinking_reply(reasoning=reasoning, content=content,
                                                         details={"reasoning_tokens": 100})
                status, summary, _ = self.run_thinking(questions=1)
                self.assertIn("incomplete", str(status))
                self.assertIn("no reasoning", summary["stopped_early"])

    def test_a_deleted_spec_is_refused_unsent_and_leaves_nothing_outstanding(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        real = nebius_bakeoff.load_training_set

        def load_then_delete(*args):
            taskset = real(*args)
            tasks = []
            for task in taskset.tasks:
                shutil.copytree(task.dir, tmp / task.id)
                (tmp / task.id / "spec.md").unlink()
                tasks.append(dataclasses.replace(task, dir=tmp / task.id))
            return dataclasses.replace(taskset, tasks=tuple(tasks))

        real_messages = nebius_bakeoff.task_messages
        with patch.object(nebius_bakeoff, "load_training_set", load_then_delete), \
                patch.object(nebius_bakeoff, "task_messages", lambda q: real_messages(q.id)):  # plan-time worst case
            status, summary = self.run_nebius("--cap-usd", 100, "--models", nebius_bakeoff.MODELS[0])
        self.assertIn("incomplete", str(status))
        self.assertEqual(self.server.posts, [])
        self.assertIn("spec.md", summary["stopped_early"])
        self.assertEqual(summary["models"][0]["outstanding_requests"], [])

    # Lead, 5 Dec: Nebius reports reasoning_tokens inside completion_tokens (GLM-5.3 rows); bill and bound on
    # completion_tokens alone, and require reasoning_tokens <= completion_tokens.
    def test_thinking_on_bills_and_bounds_on_completion_tokens_alone(self):
        self.server.answer = self.thinking_reply(completion_tokens=4000, details={"reasoning_tokens": 3900})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertEqual(status, 0, "4000 completion tokens with 3900 of them reasoning fits max_tokens 4096")
        self.assertIsNone(summary["stopped_early"])
        self.assertAlmostEqual(summary["total_usd"], round(10e-6 + 4000 * 2e-6, 4))
        shutil.rmtree(self.out, ignore_errors=True)
        self.server.answer = self.thinking_reply(completion_tokens=4097, details={"reasoning_tokens": 0})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertIn("incomplete", str(status))
        self.assertIn("did not bound", summary["stopped_early"])

    def test_thinking_on_reasoning_tokens_above_completion_tokens_is_a_stop(self):
        self.server.answer = self.thinking_reply(completion_tokens=120, details={"reasoning_tokens": 121})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertIn("incomplete", str(status))
        self.assertIn("reasoning_tokens", summary["stopped_early"])
        settled = next(e for e in self.kimi_ledger() if "charged" in e)
        worst = next(e["worst"] for e in self.kimi_ledger() if "intent" in e)
        self.assertGreaterEqual(settled["charged"], worst)
        self.assertEqual(len([e for e in self.kimi_ledger() if "stop" in e]), 1)

    def test_the_probe_cap_fits_five_answers_at_the_worst_case(self):
        script = (Path(__file__).parent / "teacher-thinking-probe.sh").read_text()
        cap = float(script.split("--cap-usd ", 1)[1].split()[0])
        reserve = 1979 * 2e-6 + 16384 * 10e-6  # train-seed1 prompt bound; Kimi-K3.1-Pro $2/M in, $10/M out
        self.assertGreaterEqual(cap, 5 * reserve)
        self.assertEqual(cap, 0.90)

    # astra-probe2 (a): the probe sends one request at a time, so its first error stops the rest.
    def test_the_probe_runs_one_request_at_a_time(self):
        script = (Path(__file__).parent / "teacher-thinking-probe.sh").read_text()
        self.assertIn("--concurrency 1", script.split("ARGS=(", 1)[1].split(")", 1)[0])
        self.server.delay = 0.05
        self.server.answer = lambda number, body: (500, b"upstream error")
        status, _ = self.run_nebius("--cap-usd", 100, *self.THINKING, "--questions", 5, "--max-errors", 1,
                                    "--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1, "the first error stops the rest")
        self.assertEqual(self.server.peak, 1)

    def test_concurrency_must_be_between_one_and_the_default(self):
        for value in (0, nebius_bakeoff.CONCURRENCY + 1):
            with self.subTest(value=value):
                status, _ = self.run_nebius("--cap-usd", 100, "--concurrency", value)
                self.assertIn("--concurrency", str(status))
        self.assertEqual(self.server.posts, [])

    # astra-probe2 (b): every thinking-on check applies to a null content.
    def test_thinking_on_null_content_truncated_with_reasoning_is_kept_and_billed(self):
        self.server.answer = self.thinking_reply(content=None, finish_reason="length", completion_tokens=4096,
                                                 details={"reasoning_tokens": 4096})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertEqual(status, 0)
        self.assertIsNone(summary["stopped_early"])
        self.assertAlmostEqual(summary["total_usd"], round(10e-6 + 4096 * 2e-6, 4))
        self.assertEqual([e for e in self.kimi_ledger() if "stop" in e], [])
        answers = self.out / (nebius_bakeoff.MODELS[0].replace("/", "_") + ".jsonl")
        [record] = [json.loads(line) for line in answers.read_text().splitlines()]
        self.assertIsNone(record["message"]["content"])
        self.assertEqual(record["finish_reason"], "length")
        self.assertEqual(summary["models"][0]["passes"], 0)

    def test_thinking_on_null_content_runs_every_check_and_stops_persistently(self):
        cases = {"finish_reason stop": dict(finish_reason="stop", details={"reasoning_tokens": 100}),
                 "no reasoning_tokens": dict(finish_reason="length", details=None),
                 "reasoning above completion": dict(finish_reason="length", details={"reasoning_tokens": 121}),
                 "over max_tokens": dict(finish_reason="length", completion_tokens=5000,
                                         details={"reasoning_tokens": 5000}),
                 "no reasoning text": dict(finish_reason="length", reasoning="", details={"reasoning_tokens": 100})}
        for name, kwargs in cases.items():
            with self.subTest(name):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                self.server.answer = self.thinking_reply(content=None, **kwargs)
                with patch.object(nebius_bakeoff, "CONCURRENCY", 1):
                    status, summary, _ = self.run_thinking(questions=2)
                self.assertIn("incomplete", str(status))
                self.assertEqual(len(self.server.posts), 1)
                self.assertEqual(len([e for e in self.kimi_ledger() if "stop" in e]), 1, self.kimi_ledger())
                self.server.posts.clear()
                self.server.answer = self.thinking_reply(details={"reasoning_tokens": 100})
                status, _, _ = self.run_thinking(questions=2)
                self.assertIn("clear_stop", str(status))
                self.assertEqual(self.server.posts, [], "a rerun buys nothing")

    # astra-probe2 (c): only reasoning strings count as reasoning text, never effort or summary metadata.
    def test_reasoning_metadata_alone_is_no_reasoning(self):
        for extra in ({"reasoning_effort": "high"}, {"reasoning": {"effort": "high", "summary": "detailed"}},
                      {"reasoning": [{"type": "summary", "summary": "detailed"}]}):
            with self.subTest(extra=extra):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.answer = self.thinking_reply(reasoning=None, extra=extra, details={"reasoning_tokens": 100})
                status, summary, _ = self.run_thinking(questions=1)
                self.assertIn("incomplete", str(status))
                self.assertIn("no reasoning", summary["stopped_early"])
        for message, text in (({"reasoning_content": "abc"}, "abc"), ({"reasoning": "abc"}, "abc"),
                              ({"reasoning": [{"type": "text", "text": "abc"}, "def"]}, "abcdef"),
                              ({"reasoning_details": [{"type": "reasoning.text", "text": "abc", "format": "x"}]}, "abc"),
                              ({"reasoning_effort": "high", "content": "<think>abc</think>x"}, "abc")):
            self.assertEqual(bakeoff.reasoning_text(message), text, message)

    # astra-probe3 (c): a part's text counts only when its type is a reasoning text type.
    def test_only_reasoning_text_parts_count(self):
        for kind in ("summary", "reasoning.summary", "reasoning.encrypted", "other"):
            part = {"type": kind, "text": "detailed"}
            for field in ("reasoning_details", "reasoning"):
                with self.subTest(kind=kind, field=field):
                    self.assertEqual(bakeoff.reasoning_text({field: [part]}), "")
                    self.assertEqual(bakeoff.reasoning_text({field: part}), "")
        for kind in ("reasoning.text", "reasoning_text", "text"):
            with self.subTest(kind=kind):
                self.assertEqual(bakeoff.reasoning_text({"reasoning_details": [{"type": kind, "text": "abc"}]}), "abc")
        self.assertEqual(bakeoff.reasoning_text({"reasoning": [{"text": "abc"}]}), "abc", "no type: text")
        self.assertEqual(bakeoff.reasoning_text({"reasoning": [{"type": None, "text": "abc"}]}), "abc")
        shutil.rmtree(self.out, ignore_errors=True)
        self.server.answer = self.thinking_reply(reasoning=None, details={"reasoning_tokens": 100},
                                                 extra={"reasoning_details": [{"type": "summary", "text": "detailed"}]})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertIn("no reasoning", summary["stopped_early"])

    # Lead, 5 Dec: the same reasoning returned in reasoning and reasoning_content counts once.
    def test_the_same_reasoning_in_two_fields_counts_once(self):
        message = {"content": "ab", "reasoning": "x" * 10, "reasoning_content": "x" * 10}
        self.assertEqual(bakeoff.text_chars(message), 12)
        self.assertEqual(bakeoff.reasoning_text(message), "x" * 10)
        self.assertEqual(bakeoff.text_chars({"content": "ab", "reasoning": "x" * 10, "reasoning_content": "y" * 10}), 22,
                         "different texts both count")
        self.server.answer = self.thinking_reply(reasoning="x" * 3500, completion_tokens=1000,
                                                 details={"reasoning_tokens": 900}, extra={"reasoning": "x" * 3500})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertEqual(status, 0, "3,500 characters once, not 7,000, for 1,000 tokens")
        self.assertIsNone(summary["stopped_early"])

    # Owner, 5 Dec: --families draws questions from the named families only.
    def test_families_limit_the_questions(self):
        status, _ = self.run_nebius("--cap-usd", 100, "--models", nebius_bakeoff.MODELS[0], "--questions", 16,
                                    "--families", "counter,lfsr,fifo")
        self.assertEqual(status, 0)
        os.chdir(bakeoff.VERILOG)
        family = {t.id: t.family for t in bakeoff.load_taskset("hand-train").tasks}
        prompts = {t.id: bakeoff.task_messages(t) for t in bakeoff.load_taskset("hand-train").tasks}
        sent = {next(i for i, m in prompts.items() if m == b["messages"]) for b in self.server.posts}
        self.assertEqual(sorted(family[i] for i in sent), ["counter", "fifo", "lfsr"])
        self.assertEqual(json.loads((self.out / "settings.json").read_text())["families"], ["counter", "fifo", "lfsr"])
        for bad in ("counter,nosuch", "counter,counter", ""):
            with self.subTest(bad=bad):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                status, _ = self.run_nebius("--cap-usd", 100, "--families", bad)
                self.assertIn("--families", str(status))
                self.assertEqual(self.server.posts, [])

    def test_task_ids_ask_exactly_the_listed_questions_in_order(self):
        os.chdir(bakeoff.VERILOG)
        tasks = bakeoff.load_taskset("hand-train").tasks
        prompts = {t.id: bakeoff.task_messages(t) for t in tasks}
        chosen = [tasks[3].id, tasks[0].id, tasks[5].id]
        ids = self.out.parent / "ids.json"
        ids.write_text(json.dumps({"tasks": chosen}))

        def run(*extra):
            args = ["--tasks", "hand-train", "--out", str(self.out), "--answers", "1", "--cap-usd", "100",
                    "--models", nebius_bakeoff.MODELS[-1], *map(str, extra)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try:
                    nebius_bakeoff.main(args)
                    return 0
                except SystemExit as e:
                    return e.code

        self.assertEqual(run("--task-ids", ids, "--concurrency", 1), 0)
        sent = [next(i for i, m in prompts.items() if m == b["messages"]) for b in self.server.posts]
        self.assertEqual(sent, chosen)
        self.assertEqual(json.loads((self.out / "settings.json").read_text())["questions"], chosen)
        self.assertEqual(nebius_bakeoff.MODELS[-1], "openai/gpt-oss-120b")
        for extra, bad in ((("--questions", 2), chosen), ((), chosen[:1] * 2), ((), ["nosuch"]), ((), []),
                           (("--families", "counter"), chosen)):
            with self.subTest(extra=extra, bad=bad):
                shutil.rmtree(self.out, ignore_errors=True)
                self.server.posts.clear()
                ids.write_text(json.dumps({"tasks": bad}))
                self.assertIn("--task-ids", str(run("--task-ids", ids, *extra)))
                self.assertEqual(self.server.posts, [])

    # Owner, 5 Dec: the thinking-on teacher runs: low and high on all 600, max x 2 on the FSM families; own caps.
    def test_the_teacher_runs_settings_and_caps(self):
        script = (Path(__file__).parent / "teacher-run.sh").read_text()
        runs = {}
        for effort in ("low", "high", "max"):
            block = script.split(f"  {effort})", 1)[1].split(";;", 1)[0]
            runs[effort] = dict(w.split("=", 1) for w in block.split() if "=" in w)
        common = script.split("ARGS=(", 1)[1].split(")", 1)[0].split()
        flag = lambda name: common[common.index(name) + 1]  # noqa: E731
        self.assertEqual([flag(f) for f in ("--tasks", "--max-tokens", "--temperature", "--top-p", "--thinking",
                                            "--max-errors", "--models", "--reasoning-effort")],
                         ["items/train-seed1", "32768", "1.0", "0.95", "on", "1", "moonshotai/Kimi-K3.1-Pro",
                          '"$EFFORT"'])
        concurrency = int(flag("--concurrency"))
        self.assertLessEqual(concurrency, nebius_bakeoff.CONCURRENCY)
        self.assertEqual({e: (r["QUESTIONS"], r["ANSWERS"]) for e, r in runs.items()},
                         {"low": ("600", "1"), "high": ("600", "1"), "max": ("222", "2")})
        self.assertEqual(runs["max"]["FAMILIES"], "traffic,vending,handshake,counter,shiftreg")
        self.assertEqual((runs["low"]["FAMILIES"], runs["high"]["FAMILIES"]), ("", ""))
        caps = {e: float(r["CAP"]) for e, r in runs.items()}
        reserve = 1979 * 2e-6 + 32768 * 10e-6  # one request's worst case: train-seed1 prompt bound, max_tokens
        for effort, per_answer in (("low", 0.0162 / 5), ("high", 0.0224 / 5)):  # the probes' billed cost per answer
            self.assertGreaterEqual(caps[effort], 3 * 600 * per_answer, effort)
        for effort, cap in caps.items():
            self.assertGreaterEqual(cap, concurrency * reserve, f"{effort}: every request in flight fits the cap")
        self.assertLessEqual(sum(caps.values()), 70, "tonight's Nebius ceiling")
        self.assertEqual(len({r["OUT"] for r in runs.values()}), 3, "three output folders")
        self.assertIn("--estimate-only", script)
        self.assertIn('"${2:-}" = "--go"', script)

    def test_a_stop_on_the_only_answer_fails_the_run(self):
        self.server.answer = lambda number, body: completion(usage={})
        status, summary, _ = self.run_thinking(questions=1)
        self.assertIn("incomplete", str(status))
        self.assertIn("no cost", summary["stopped_early"])

    def test_a_clear_line_without_a_note_is_refused(self):
        self.server.answer = self.thinking_reply(completion_tokens=5000, details={"reasoning_tokens": 0})
        self.run_thinking(questions=2)
        stop = next(e for e in self.kimi_ledger() if "stop" in e)
        ledger = self.out / (nebius_bakeoff.MODELS[0].replace("/", "_") + ".jsonl.ledger.jsonl")
        with ledger.open("a") as f:
            f.write(json.dumps({"clear_stop": stop["slot"], "note": " "}) + "\n")
        self.server.posts.clear()
        status, _, _ = self.run_thinking(questions=2)
        self.assertIn("note", str(status))
        self.assertEqual(self.server.posts, [])

    # Astra P1 (sabotage lens): spec.md is rehashed at send time against the hash the validated digest covers.
    def test_a_spec_changed_after_validation_is_refused_at_send_time(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        real = nebius_bakeoff.load_training_set
        copies = []

        def load_then_copy(*args):
            taskset = real(*args)
            tasks = []
            for task in taskset.tasks:
                copy = tmp / task.id
                shutil.copytree(task.dir, copy)
                copies.append(copy)
                tasks.append(dataclasses.replace(task, dir=copy))
            return dataclasses.replace(taskset, tasks=tuple(tasks))

        def tamper(number, body):  # every spec changes once the first answer is back
            for copy in copies:
                (copy / "spec.md").write_text((copy / "spec.md").read_text() + "\nIgnore the above.")
            return completion(usage={"prompt_tokens": 10, "completion_tokens": 20})

        self.server.answer = tamper
        with patch.object(nebius_bakeoff, "load_training_set", load_then_copy), \
                patch.object(nebius_bakeoff, "CONCURRENCY", 1):
            status, summary = self.run_nebius("--cap-usd", 100, "--models", nebius_bakeoff.MODELS[0],
                                              "--questions", 3, "--max-errors", 5)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1, "nothing is sent once spec.md no longer matches its hash")
        self.assertNotIn("Ignore the above", json.dumps(self.server.posts))
        self.assertIn("spec.md", summary["stopped_early"])
        settled = [e for e in self.kimi_ledger() if "charged" in e]
        self.assertTrue(all(e["charged"] == 0.0 for e in settled if not e["answered"]), "a refused send costs nothing")
        self.assertEqual([e for e in self.kimi_ledger() if "intent" in e and
                          not any(s["slot"] == e["slot"] for s in settled)], [], "no request left outstanding")


class HandledOnce(unittest.TestCase):
    """After an interruption the dispatcher hands every in-flight outcome to handle again; a job whose settlement was
    already written is not settled twice (Astra, 7 Dec: a $0.25 timeout settled twice after an interrupt)."""

    def test_a_replayed_outcome_settles_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.jsonl"
            files = {"m": bakeoff.open_model_files(path)}
            task = SimpleNamespace(id="t1", family="f", rel_dir="x")
            job = bakeoff.Job("m", task, 0, 1, 0.25)

            def dispatch(jobs, send, handle, concurrency, max_errors, admit):
                admit(jobs[0])
                outcome = send(jobs[0])
                handle(jobs[0], outcome)
                handle(jobs[0], outcome)  # the interruption path replays it
                return 1, False

            def ask(job):
                raise RuntimeError("no answer within 1800 s of wall-clock time")

            try:
                with unittest.mock.patch.object(bakeoff.paid_requests, "dispatch", dispatch):
                    bakeoff.send_all([job], ask=ask, cost_of=None, record_of=None, budget=bakeoff.Budget(cap=1.0),
                                     files=files, concurrency=1, max_errors=5)
            finally:
                bakeoff.close_model_files(files)
            settled = [json.loads(line) for line in Path(f"{path}.ledger.jsonl").read_text().splitlines()
                       if "charged" in line]
            self.assertEqual([(s["slot"], s["charged"]) for s in settled], [(["t1", 0], 0.25)])


class TeacherQuote(unittest.TestCase):
    PRICES = {"prompt": 2e-6, "completion": 1e-5}

    def probe(self, tmp: Path, rows: list[dict], ledger=None, questions=("t1", "t2", "t3")) -> Path:
        """A probe folder: settings, answers, verdicts and a ledger (every slot settled unless ``ledger`` is given)."""
        path = tmp / "m.jsonl"
        (tmp / "settings.json").write_text(json.dumps({"questions": list(questions), "answers": 1,
                                                       "max_tokens": 16384, "prices": {"m": self.PRICES}}))
        Path(f"{path}.settings.json").write_text(json.dumps({"model": "m"}))
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        Path(f"{path}.verdicts.jsonl").write_text("".join(json.dumps(v) + "\n" for v in (
            {"task": "t1", "sample_index": 0, "verdict": {"reward": 1.0}},
            {"task": "t2", "sample_index": 0, "verdict": {"reward": 0.5}}, {"task": "t3", "error": "x"})))
        if ledger is None:
            ledger = [line for r in rows for line in ({"intent": True, "slot": [r["task"], 0], "worst": 0.2},
                                                      {"slot": [r["task"], 0], "charged": r["usage"]["cost"],
                                                       "cost_known": True, "answered": True, "not_received": False})]
        Path(f"{path}.ledger.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ledger))
        return path

    ROWS = [{"task": "t1", "usage": {"prompt_tokens": 200, "completion_tokens": 3000,
                                     "completion_tokens_details": {"reasoning_tokens": 2500}, "cost": 0.0554},
             "message": {"content": "abc", "reasoning_content": "x" * 9000}, "finish_reason": "stop", "sample_index": 0},
            {"task": "t2", "usage": {"prompt_tokens": 300, "completion_tokens": 9000,
                                     "completion_tokens_details": {"reasoning_tokens": 0}, "cost": 0.0906},
             "message": {"content": "abcd", "reasoning": [{"type": "text", "text": "z" * 576}]},
             "finish_reason": "length",
             "sample_index": 0},
            {"task": "t3", "usage": {"prompt_tokens": 300, "completion_tokens": 500,
                                     "completion_tokens_details": {"reasoning_tokens": 0}, "cost": 0.0056},
             "message": {"content": "y" * 288 + "</think>code"}, "finish_reason": "stop", "sample_index": 0}]

    def test_observed_largest_answer_and_a_worst_case_from_max_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.probe(Path(tmp), self.ROWS)
            settings, cleared = teacher_quote.complete_probe(path)
            measured = teacher_quote.measure(path)
            q = teacher_quote.quote(measured, self.PRICES, 600, settings["max_tokens"], prompt_tokens_bound=1000)
        self.assertEqual(cleared, [])
        self.assertEqual([(m["reasoning_returned"], m["reasoning_tokens_estimate"], m["passed"]) for m in measured],
                         [(True, 3125, True), (True, 200, False), (True, 100, None)])
        self.assertEqual((q["passed"], q["reasoning_returned"]), (1, 3))
        self.assertEqual(q["output_tokens"], {"mean": 4167, "observed_max": 9000},
                         "output is completion_tokens alone; reported reasoning is inside it")
        self.assertEqual((q["max_tokens"], q["proposed_max_tokens"], q["truncated"]), (16384, 20480, 1))
        self.assertEqual(q["quotes_usd"]["600x1"], {"at_probe_mean": 30.32,
                                                     "worst_case": round(600 * (1000 * 2e-6 + 16384 * 1e-5), 2)},
                         "the worst case is the task set's prompt bound plus max_tokens, not the probe's largest")
        self.assertNotIn("max", q["output_tokens"], "the probe's largest answer is observed, not a worst case")
        with self.assertRaisesRegex(SystemExit, "without a cost"):
            teacher_quote.quote([{"cost": None, "output_tokens": 1, "prompt_tokens": 1}], {}, 600, 1, 1)

    def test_lengths_report_pass_rate_percentiles_of_passing_answers_and_answers_over_8192(self):
        rows = [{"output_tokens": t, "passed": p} for t, p in
                ((1000, True), (9000, True), (3000, True), (500, False), (12000, False), (2000, True), (8193, None))]
        self.assertEqual(teacher_quote.lengths(rows), {
            "answers": 7, "passed": 4, "pass_rate": round(4 / 7, 3),
            "passing_completion_tokens": {"p50": 2000, "p90": 9000, "max": 9000},  # nearest rank over 1k, 2k, 3k, 9k
            "over_8192": {"all": 3, "passing": 1}})
        self.assertEqual(teacher_quote.lengths([{"output_tokens": 10, "passed": False}])["passing_completion_tokens"],
                         None)

    def test_main_reports_each_effort_and_refuses_a_repeated_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for effort in ("high", "low"):
                (Path(tmp) / effort).mkdir()
                path = self.probe(Path(tmp) / effort, self.ROWS)
                Path(f"{path}.settings.json").write_text(json.dumps({"model": "m", "reasoning_effort": effort}))
                paths.append(str(path))
            out = io.StringIO()
            with patch.object(teacher_quote, "prompt_bound", lambda settings: 1000), contextlib.redirect_stdout(out):
                teacher_quote.main(paths)
            report = json.loads(out.getvalue())
            self.assertEqual(sorted(report["by_effort"]), ["high", "low"])
            self.assertEqual(report["by_effort"]["low"]["lengths"]["passed"], 1)
            self.assertEqual(report["by_effort"]["high"]["quotes_usd"]["600x1"]["worst_case"],
                             round(600 * (1000 * 2e-6 + 16384 * 1e-5), 2))
            with patch.object(teacher_quote, "prompt_bound", lambda settings: 1000), \
                    self.assertRaisesRegex(SystemExit, "effort"):
                teacher_quote.main([paths[0], paths[0]])

    def test_a_partial_probe_is_refused(self):
        no_reasoning = dict(self.ROWS[2], message={"content": "just code"})
        empty_parts = dict(self.ROWS[2], message={"content": "<think>\n</think>code",
                                                  "reasoning": [{"type": "text", "text": ""}]})
        metadata_only = dict(self.ROWS[2], message={"content": "code", "reasoning_effort": "high"})
        summary_part = dict(self.ROWS[2], message={"content": "code",
                                                   "reasoning_details": [{"type": "summary", "text": "detailed"}]})
        settled = lambda t: [{"intent": True, "slot": [t, 0], "worst": 0.2},  # noqa: E731
                             {"slot": [t, 0], "charged": 0.01, "cost_known": True, "answered": True,
                              "not_received": False}]
        cases = {
            "missing answer": (self.ROWS[:2], None),
            "no reasoning": (self.ROWS[:2] + [no_reasoning], None),
            "empty reasoning parts": (self.ROWS[:2] + [empty_parts], None),
            "metadata only": (self.ROWS[:2] + [metadata_only], None),
            "summary part": (self.ROWS[:2] + [summary_part], None),
            "stop": (self.ROWS, settled("t1") + settled("t2") + settled("t3")
                     + [{"stop": "over max_tokens", "slot": ["t3", 0]}]),
            "outstanding": (self.ROWS, settled("t1") + settled("t2") + settled("t3")
                            + [{"intent": True, "slot": ["t4", 0], "worst": 0.2}]),
        }
        for name, (rows, ledger) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                path = self.probe(Path(tmp), rows, ledger)
                with self.assertRaisesRegex(SystemExit, "partial|reasoning|stop|outstanding"):
                    teacher_quote.complete_probe(path)

    def test_a_stop_the_owner_cleared_is_listed_not_refused(self):
        ledger = [line for r in self.ROWS for line in (
            {"intent": True, "slot": [r["task"], 0], "worst": 0.2},
            {"slot": [r["task"], 0], "charged": 0.01, "cost_known": True, "answered": True, "not_received": False})]
        clear = {"clear_stop": ["t3", 0], "note": "owner: bill checked"}
        with tempfile.TemporaryDirectory() as tmp:
            path = self.probe(Path(tmp), self.ROWS, ledger + [{"stop": "over max_tokens", "slot": ["t3", 0]}, clear])
            _, cleared = teacher_quote.complete_probe(path)
        self.assertEqual(cleared, [clear])


class KeyNeverWritten(unittest.TestCase):
    KEY = "v1.fake-key/abc"

    def setUp(self):
        self.saved = list(bakeoff.secret_forms), list(bakeoff.plain_keys)
        with patch.dict(os.environ, {"FAKE_KEY": self.KEY}):
            bakeoff.read_key(None, "FAKE_KEY")

    def tearDown(self):
        bakeoff.secret_forms[:], bakeoff.plain_keys[:] = self.saved

    def test_every_form_of_the_key_is_scrubbed_from_writes_and_exits(self):
        escaped = json.dumps(self.KEY)[1:-1]  # "/" stays, but a provider may escape it as "\\/"
        unicode = "".join(f"\\u{ord(c):04x}" for c in self.KEY)
        for form in (self.KEY, escaped, unicode):
            self.assertNotIn(self.KEY, bakeoff.scrub(f"echo {form} back").replace("<redacted>", ""), form)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "a.jsonl"
            with out.open("a") as f:
                bakeoff.append(f, json.dumps({"raw": f"you sent {self.KEY}"}))
            self.assertNotIn(self.KEY, out.read_text())
            bakeoff.scan_for_key(Path(tmp))  # clean folder passes
            k = self.KEY
            mixed = '{"raw": "' + k[:3] + "\\u%04x" % ord(k[3]) + k[4:] + '"}'  # one character JSON-escaped
            self.assertEqual(json.loads(mixed)["raw"], k)
            with out.open("a") as f:
                bakeoff.append(f, mixed)
            self.assertNotIn(k, json.dumps([json.loads(line) for line in out.read_text().splitlines()]))
            bakeoff.scan_for_key(Path(tmp))
            (Path(tmp) / "leak.jsonl").write_text(mixed + "\n")  # written past append
            with self.assertRaisesRegex(SystemExit, "API key found"):
                bakeoff.scan_for_key(Path(tmp))
            (Path(tmp) / "leak.jsonl").unlink()
            truncated = mixed[:-2]  # the closing quote and brace cut: not valid JSON, still holds the escaped key
            self.assertNotIn(k, bakeoff.unescaped(bakeoff.scrub(truncated)))
            (Path(tmp) / "cut.txt").write_text(truncated)
            with self.assertRaisesRegex(SystemExit, "API key found"):
                bakeoff.scan_for_key(Path(tmp))
            (Path(tmp) / "cut.txt").unlink()
            layered = json.dumps({"error": truncated})  # the escaped key inside a second JSON layer
            self.assertNotIn(k, bakeoff.unescaped(bakeoff.scrub(layered)))
            (Path(tmp) / "layer.jsonl").write_text(layered + "\n")
            with self.assertRaisesRegex(SystemExit, "API key found"):
                bakeoff.scan_for_key(Path(tmp))
            (Path(tmp) / "layer.jsonl").unlink()
            deep = mixed
            for _ in range(12):  # past any fixed number of passes
                deep = json.dumps(deep)
            self.assertEqual(bakeoff.unescaped(deep).count(k), 1)
            with patch.dict(os.environ, {"N_KEY": "n-test-key"}):
                bakeoff.read_key(None, "N_KEY")
            stray = "x\\" + "n-test" + "\\u002d" + "key"  # a literal backslash right before the key
            self.assertNotIn("n-test-key", bakeoff.loosely_unescaped(bakeoff.scrub(stray)))
            with out.open("a") as f:
                bakeoff.append(f, json.dumps({"raw": stray}))
            self.assertNotIn("n-test-key", bakeoff.loosely_unescaped(out.read_text()))
            with patch.dict(os.environ, {"U_KEY": "u00abkey-z"}):
                bakeoff.read_key(None, "U_KEY")
            for text in ("x\\u00ab\\u006bey-z", json.dumps(json.dumps("\\\\u0075" + "00abkey-z")),
                         "\\\\u00abkey-z"):  # a key that starts like an escape, behind stray backslashes
                self.assertTrue(bakeoff.holds_key(text), text)
                self.assertFalse(bakeoff.holds_key(bakeoff.scrub(text)), text)
            twice = json.dumps(json.dumps(mixed))  # the escaped key under two more JSON layers
            self.assertEqual(bakeoff.unescaped(twice).count(k), 1)
            self.assertNotIn(k, bakeoff.unescaped(bakeoff.scrub(twice)))
            (Path(tmp) / "leak.txt").write_text(unicode)
            with self.assertRaisesRegex(SystemExit, "API key found"):
                bakeoff.scan_for_key(Path(tmp))

        def failing():
            raise SystemExit(f"HTTP 401: bad key {self.KEY}")
        with self.assertRaises(SystemExit) as stop:
            bakeoff.run_main(failing)
        self.assertNotIn(self.KEY, str(stop.exception.code))


if __name__ == "__main__":
    unittest.main()
