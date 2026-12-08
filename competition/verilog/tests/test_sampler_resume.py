"""eval/sample_completions.py spends only through its gate and never loses a paid answer: settings first, one writer,
each answer appended as it returns and before any check, one POST per attempt, a bounded number in flight, and a
resumed run asks only for the missing slots. Run: python3 -m unittest discover -s tests -v"""

import contextlib
import io
import json
import re
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import isolation  # noqa: E402
from eval import paid_requests, sample_completions  # noqa: E402
import train_intake  # noqa: E402
from tasksets import load_taskset  # noqa: E402

N = 2
SLOTS = len(load_taskset("hand-heldout").tasks) * N


def reply(payload):
    return {"choices": [{"message": {"content": f"answer {payload['seed']}"}, "finish_reason": "stop"}],
            "usage": {"completion_tokens": 3}}


def with_ids(payload):
    return {**reply(payload), "prompt_token_ids": [1, 2]} | {
        "choices": [{**reply(payload)["choices"][0], "token_ids": [3, 4]}]}


def argv(out: Path, *extra, ids=False, max_requests=SLOTS) -> list:
    return ["--base-url", "http://stub", "--model", "stub", "--model-revision", "stub@0",
            *([] if ids else ["--no-token-ids"]), "--split", "heldout", "--n", str(N), "--concurrency", "2",
            "--max-requests", str(max_requests), "--out", str(out), *map(str, extra)]


def sample(args: list, requester) -> tuple[int, list]:
    """(exit status, payloads sent) of one sampler run with ``requester`` answering each POST (a dict is sent back as
    JSON, bytes as they are)."""
    sent, lock = [], threading.Lock()

    def fake(base_url, payload, timeout):
        payload = json.loads(payload)
        with lock:
            sent.append(payload)
        answer = requester(payload)
        return answer if isinstance(answer, bytes) else json.dumps(answer).encode()

    with patch.object(paid_requests, "post", fake), contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        try:
            status = sample_completions.main(args)
        except SystemExit as e:
            status = e.code
    return status, sent


def slots(out: Path) -> list:
    return [(r["task"], r["sample_index"]) for r in map(json.loads, out.read_text().splitlines())]


class Passing(unittest.TestCase):
    """Isolation passes for every set here; the gate itself is tested in IsolationGate."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "answers.jsonl"
        self.settings = Path(str(self.out) + ".settings.json")
        mock = patch.object(isolation, "verify_report", lambda report, taskset: None)
        mock.start()
        self.addCleanup(mock.stop)


class StopFile(Passing):
    """--stop-file: the dispatcher checks it before each new request; in-flight answers are written once, the run exits
    STOPPED_EXIT and a rerun resumes; every returned body is logged in arrival order."""

    def stop_at(self, nth: int, stop: Path, finish="stop"):
        count, lock = [], threading.Lock()

        def requester(payload):
            with lock:
                count.append(1)
                if len(count) == nth:
                    stop.touch()
            time.sleep(0.02)
            answer = reply(payload)
            answer["choices"][0]["finish_reason"] = finish
            return answer
        return requester

    def test_a_stop_file_stops_new_requests_and_keeps_those_in_flight_once(self):
        stop = self.out.parent / "stop"
        status, sent = sample(argv(self.out, "--stop-file", stop), self.stop_at(4, stop, "length"))
        self.assertEqual(status, sample_completions.STOPPED_EXIT)
        self.assertLess(len(sent), SLOTS, "queued requests are not sent")
        kept = slots(self.out)
        self.assertEqual(len(kept), len(sent), "every request sent is written")
        self.assertEqual(len(kept), len(set(kept)), "and written once")
        arrivals = [json.loads(line) for line in Path(f"{self.out}.arrivals.jsonl").read_text().splitlines()]
        self.assertEqual([(r["task"], r["sample_index"]) for r in arrivals], kept, "arrival order, probe included")
        self.assertEqual({r["finish_reason"] for r in arrivals}, {"length"})
        stop.unlink()
        status, resent = sample(argv(self.out, "--stop-file", stop), reply)
        self.assertEqual((status, len(resent)), (0, SLOTS - len(kept)), "a rerun asks only for the rest")

    def test_without_the_file_appearing_the_run_completes(self):
        stop = self.out.parent / "stop"
        status, sent = sample(argv(self.out, "--stop-file", stop), reply)
        self.assertEqual((status, len(sent)), (0, SLOTS))
        self.assertEqual(len(Path(f"{self.out}.arrivals.jsonl").read_text().splitlines()), SLOTS)

    def test_a_stop_after_a_failed_request_is_a_failure(self):
        stop = self.out.parent / "stop"
        count = []

        def flaky(payload):
            count.append(1)
            if len(count) == 3:
                stop.touch()
                return b"not json"
            time.sleep(0.02)
            return reply(payload)

        status, _ = sample(argv(self.out, "--stop-file", stop), flaky)
        self.assertNotEqual(status, sample_completions.STOPPED_EXIT)
        self.assertNotEqual(status, 0)

    def test_the_probe_checks_the_stop_file_too(self):
        stop = self.out.parent / "stop"
        stop.touch()
        status, sent = sample(argv(self.out, "--stop-file", stop), reply)
        self.assertEqual((status, sent), (sample_completions.STOPPED_EXIT, []))

    def test_a_failed_arrival_write_fails_the_run_and_never_writes_an_answer_twice(self):
        stop = self.out.parent / "stop"
        real, calls = paid_requests.append_durably, []

        def flaky(f, line):
            if str(getattr(f, "name", "")).endswith(".arrivals.jsonl"):
                calls.append(1)
                if len(calls) == 3:
                    raise OSError("disk full")
            real(f, line)

        def slow(payload):
            time.sleep(0.02)
            return reply(payload)

        with patch.object(paid_requests, "append_durably", flaky):
            status, sent = sample(argv(self.out, "--stop-file", stop), slow)
        self.assertNotIn(status, (0, sample_completions.STOPPED_EXIT))
        kept = slots(self.out)
        self.assertEqual(len(kept), len(set(kept)), "no answer written twice")
        self.assertEqual(len(kept), len(sent), "every answer sent is written")
        self.assertLess(len(sent), SLOTS, "nothing new is sent after the failure")

    def test_a_stop_after_the_last_job_reports_nothing_unsent(self):
        started = []
        errors, dropped = paid_requests.dispatch(range(3), lambda j: started.append(j) or j, lambda j, o: False, 1, 1,
                                                 stop_requested=lambda: len(started) >= 3)
        self.assertEqual((errors, dropped, started), (0, False, [0, 1, 2]))

    def test_an_error_limit_on_the_last_job_reports_nothing_unsent(self):
        started = []
        errors, dropped = paid_requests.dispatch(range(3), lambda j: started.append(j) or j, lambda j, o: True, 1, 3)
        self.assertEqual((errors, dropped, started), (3, False, [0, 1, 2]))
        started.clear()
        errors, dropped = paid_requests.dispatch(range(5), lambda j: started.append(j) or j, lambda j, o: True, 1, 3)
        self.assertEqual((errors, dropped, started), (3, True, [0, 1, 2]), "work remains: reported, never sent")

    def test_the_dispatcher_checks_before_taking_a_job(self):
        taken, started = [], []

        def jobs():
            for i in range(10):
                taken.append(i)
                yield i
        errors, dropped = paid_requests.dispatch(jobs(), lambda j: started.append(j) or j, lambda j, o: False, 1, 1,
                                                 stop_requested=lambda: len(started) >= 3)
        self.assertEqual((errors, dropped, started), (0, True, [0, 1, 2]))
        self.assertLessEqual(len(taken), 4, "at most one job is looked at to learn that work remains")
        self.assertEqual(paid_requests.dispatch(range(4), lambda j: j, lambda j, o: False, 2, 1), (0, False),
                         "positional callers are unchanged")


class Shard(Passing):
    """--shard I/M: the tasks at positions I, I+M, ... in id order; shards are disjoint, cover the set together, are
    recorded in the settings and resume on their own."""

    TRAIN = sorted(t.id for t in load_taskset("hand-train").tasks)

    def train(self, out, shard):
        return argv(out, "--split", "train", "--shard", shard, ids=True, max_requests=len(self.TRAIN) * N)

    def test_shards_are_disjoint_cover_the_set_and_resume(self):
        seen = []
        for i in range(3):
            out = self.out.parent / f"shard{i}.jsonl"
            status, sent = sample(self.train(out, f"{i}/3"), with_ids)
            self.assertEqual((status, len(sent)), (0, len(self.TRAIN[i::3]) * N))
            got = sorted({t for t, _ in slots(out)})
            self.assertEqual(got, self.TRAIN[i::3])
            self.assertEqual(json.loads(Path(f"{out}.settings.json").read_text())["tasks"], self.TRAIN[i::3])
            self.assertEqual(sample(self.train(out, f"{i}/3"), with_ids), (0, []), "a rerun resumes: nothing sent")
            seen += got
        self.assertEqual(sorted(seen), self.TRAIN)

    def test_a_shard_is_a_setting_a_resume_must_match(self):
        self.assertEqual(sample(self.train(self.out, "0/3"), with_ids)[0], 0)
        status, sent = sample(self.train(self.out, "1/3"), with_ids)
        self.assertIn("other settings", str(status))
        self.assertEqual(sent, [])

    def test_bad_shards_are_refused_before_sending(self):
        for bad in ("3/3", "-1/3", "0/0", "1", "a/b", f"0/{len(self.TRAIN) + 1}"):
            with self.subTest(bad=bad):
                status, sent = sample(self.train(self.out, bad), with_ids)
                self.assertIn("--shard", str(status))
                self.assertEqual(sent, [])
        status, sent = sample(argv(self.out, "--shard", "0/2"), reply)
        self.assertIn("--shard", str(status), "an eval-side set is sampled whole")
        self.assertEqual(sent, [])


class TaskIds(Passing):
    """--task-ids: a recorded subset of a training set (id order), alone or split further by --shard."""
    TRAIN = Shard.TRAIN

    def test_a_subset_is_sampled_recorded_and_sharded(self):
        subset = self.TRAIN[1::2][:6]
        out = self.out.parent / "sub.jsonl"
        args = argv(out, "--split", "train", "--task-ids", ",".join(reversed(subset)), ids=True,
                    max_requests=len(subset) * N)
        status, sent = sample(args, with_ids)
        self.assertEqual((status, len(sent)), (0, len(subset) * N))
        self.assertEqual(sorted({t for t, _ in slots(out)}), subset)
        self.assertEqual(json.loads(Path(f"{out}.settings.json").read_text())["tasks"], subset)
        seen = []
        for i in range(2):
            part = self.out.parent / f"sub{i}.jsonl"
            args = argv(part, "--split", "train", "--task-ids", ",".join(subset), "--shard", f"{i}/2", ids=True,
                        max_requests=len(subset) * N)
            self.assertEqual(sample(args, with_ids)[0], 0)
            got = sorted({t for t, _ in slots(part)})
            self.assertEqual(got, subset[i::2])
            seen += got
        self.assertEqual(sorted(seen), subset)

    def test_bad_subsets_are_refused_before_sending(self):
        a, b = self.TRAIN[:2]
        for bad in (f"{a},{a}", f"{a},nosuch", "", f"{a},,{b}"):
            with self.subTest(bad=bad):
                status, sent = sample(argv(self.out, "--split", "train", "--task-ids", bad, ids=True), with_ids)
                self.assertIn("--task-ids", str(status))
                self.assertEqual(sent, [])
        for extra in (["--split", "train", "--task-limit", "2"], []):
            with self.subTest(extra=extra):
                status, sent = sample(argv(self.out, *extra, "--task-ids", a, ids=bool(extra)), with_ids)
                self.assertIn("--task-ids", str(status))
                self.assertEqual(sent, [])


class Resume(Passing):
    def test_settings_are_written_before_the_first_request(self):
        seen = []

        def check(payload):
            seen.append(self.settings.exists())
            return reply(payload)

        status, _ = sample(argv(self.out), check)
        self.assertEqual(status, 0)
        self.assertTrue(seen and all(seen))

    def test_an_interrupted_run_resumes_without_losing_or_repeating_answers(self):
        count, lock = [], threading.Lock()

        def stop_at_the_sixth(payload):
            with lock:
                count.append(1)
                sixth = len(count) == 6
            if sixth:
                raise KeyboardInterrupt  # not an Exception: ends the run like Ctrl-C
            time.sleep(0.05)  # a request takes time, so the queue is not drained before the interruption is seen
            return reply(payload)

        with self.assertRaises(KeyboardInterrupt):
            status, sent = sample(argv(self.out), stop_at_the_sixth)
        before = self.out.read_bytes()
        kept = slots(self.out)
        self.assertEqual(len(kept), len(count) - 1, "every answer that came back is on disk")
        self.assertLess(len(count), SLOTS - 2, "queued requests are not sent after the interruption")
        status, sent = sample(argv(self.out), reply)
        self.assertEqual(status, 0)
        self.assertTrue(self.out.read_bytes().startswith(before), "paid answers are kept as they were")
        self.assertEqual(len(sent), SLOTS - len(kept), "only the missing slots are asked for")
        self.assertEqual(sorted(slots(self.out)), sorted({(t.id, i) for t in load_taskset("hand-heldout").tasks
                                                          for i in range(N)}))
        status, sent = sample(argv(self.out), reply)
        self.assertEqual((status, sent), (0, []))

    def test_a_failed_probe_does_not_block_a_corrected_rerun(self):
        def down(payload):
            raise RuntimeError("server down")

        status, sent = sample(argv(self.out), down)
        self.assertIn("probe request failed", str(status))
        self.assertEqual(len(sent), 1)
        status, sent = sample(argv(self.out, "--temperature", "0.2"), reply)
        self.assertEqual((status, len(sent)), (0, SLOTS))
        self.assertEqual(json.loads(self.settings.read_text())["temperature"], 0.2)

    def test_answers_without_settings_are_refused_untouched(self):
        self.out.write_text('{"task": "abs_diff8"}\n')
        status, sent = sample(argv(self.out), reply)
        self.assertIn("without", str(status))
        self.assertEqual((sent, self.out.read_text()), ([], '{"task": "abs_diff8"}\n'))

    def test_other_settings_are_refused_untouched(self):
        self.assertEqual(sample(argv(self.out), reply)[0], 0)
        before = self.out.read_bytes()
        status, sent = sample(argv(self.out, "--temperature", "0.2"), reply)
        self.assertIn("other settings", str(status))
        self.assertEqual((sent, self.out.read_bytes()), ([], before))

    def test_a_torn_last_line_is_moved_aside(self):
        self.assertEqual(sample(argv(self.out), reply)[0], 0)
        lines = self.out.read_text().splitlines(keepends=True)
        self.out.write_text("".join(lines[:-1]) + lines[-1][:20])
        status, sent = sample(argv(self.out), reply)
        self.assertEqual((status, len(sent)), (0, 1))
        self.assertEqual(Path(str(self.out) + ".torn").read_text(), lines[-1][:20] + "\n")
        self.assertEqual(len(slots(self.out)), SLOTS)

    def test_resume_streams_the_answers_file(self):
        self.assertEqual(sample(argv(self.out), reply)[0], 0)
        lines = self.out.read_text().splitlines(keepends=True)
        self.out.write_text("".join(lines[:-1]))
        out = self.out
        real_bytes, real_text = Path.read_bytes, Path.read_text

        def no_whole_read(real):
            def read(path, *args, **kwargs):
                if path == out:
                    raise AssertionError("the answers file is read whole")
                return real(path, *args, **kwargs)
            return read

        with patch.object(Path, "read_bytes", no_whole_read(real_bytes)), \
                patch.object(Path, "read_text", no_whole_read(real_text)):
            status, sent = sample(argv(self.out), reply)
        self.assertEqual((status, len(sent)), (0, 1))


class Interruption(Passing):
    def test_a_complete_last_answer_missing_its_newline_is_kept_not_bought_again(self):
        self.assertEqual(sample(argv(self.out), reply)[0], 0)
        self.out.write_text(self.out.read_text()[:-1])
        status, sent = sample(argv(self.out), reply)
        self.assertEqual((status, sent), (0, []))
        self.assertFalse(Path(str(self.out) + ".torn").exists())
        self.assertEqual(len(slots(self.out)), SLOTS)

    def test_a_writer_failure_while_stopping_keeps_the_other_answers_and_is_reported(self):
        written, gate = [], threading.Event()

        def send(job):
            if job == 0:
                raise KeyboardInterrupt
            gate.wait(5)
            return job

        def handle(job, outcome):
            if job == 1:
                raise OSError("disk full")
            written.append(job)
            return False

        threading.Timer(0.2, gate.set).start()
        with self.assertRaisesRegex(RuntimeError, "could not be written while stopping"):
            paid_requests.dispatch(range(4), send, handle, 4, 3)
        self.assertEqual(sorted(written), [2, 3])

    def test_nonpositive_concurrency_is_refused_before_any_request(self):
        status, sent = sample(argv(self.out, "--concurrency", "0"), reply)
        self.assertIn("positive", str(status))
        self.assertEqual(sent, [])

    def test_malformed_responses_are_not_taken_as_answers(self):
        def no_content(payload):
            return {"choices": [{"message": {}, "finish_reason": "stop"}]}

        status, sent = sample(argv(self.out), no_content)
        self.assertIn("probe request failed", str(status))
        self.assertEqual(self.out.read_text(), "")

        def string_ids(payload):
            out = with_ids(payload)
            out["choices"][0]["token_ids"] = ["3", "4"]
            return out

        status, _ = sample(argv(self.out, ids=True), string_ids)
        self.assertTrue(json.loads(self.out.read_text().splitlines()[0])["token_ids_missing"])

    def test_thinking_on_null_content_cut_at_length_is_a_kept_truncated_answer(self):
        # The reasoning never closed within max_tokens: vLLM's reasoning parser returns content null.
        def cut(payload, finish="length"):
            return {"choices": [{"message": {"content": None, "reasoning": "still thinking"}, "finish_reason": finish}],
                    "usage": {"completion_tokens": 16384}}
        status, sent = sample(argv(self.out, "--thinking", "on"), cut)
        self.assertEqual((status, len(sent)), (0, SLOTS))
        rows = [json.loads(line) for line in self.out.read_text().splitlines()]
        self.assertEqual(len(rows), SLOTS)
        self.assertTrue(all(r["message"] == {"role": "assistant", "content": "", "reasoning": "still thinking"}
                            and r["finish_reason"] == "length" for r in rows))
        self.assertEqual(sample(argv(self.out, "--thinking", "on"), cut)[1], [])  # resumes as answered
        for name, args, finish in (("other finish", ["--thinking", "on"], "stop"), ("thinking off", [], "length")):
            with self.subTest(name):
                out = self.out.with_name(name.replace(" ", "_") + ".jsonl")
                status, sent = sample(argv(out, *args), lambda p: cut(p, finish))
                self.assertIn("probe request failed", str(status))
                self.assertFalse(out.exists() and out.read_text().strip())

    def test_resume_refuses_a_row_without_answer_text(self):
        self.assertEqual(sample(argv(self.out), reply)[0], 0)
        rows = [json.loads(line) for line in self.out.read_text().splitlines()]
        rows[0]["message"].pop("content")
        self.out.write_text("".join(json.dumps(r) + "\n" for r in rows))
        status, sent = sample(argv(self.out), reply)
        self.assertIn("string content", str(status))
        self.assertEqual(sent, [])

    def test_an_oversized_body_is_refused(self):
        class Big(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Length", "100")
                self.end_headers()
                self.wfile.write(b"x" * 100)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Big)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with patch.object(paid_requests, "MAX_BODY_BYTES", 50), self.assertRaisesRegex(RuntimeError, "over 50"):
            paid_requests.post(f"http://127.0.0.1:{server.server_port}", b"{}", 5)


class CheckOnly(Passing):
    def test_check_only_runs_the_gate_and_sends_and_writes_nothing(self):
        status, sent = sample(argv(self.out, "--check-only"), reply)
        self.assertEqual((status, sent), (0, []))
        self.assertFalse(self.settings.exists())
        status, sent = sample(argv(self.out, "--check-only", max_requests=SLOTS - 1), reply)
        self.assertIn("more than --max-requests", str(status))

        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        with patch.object(isolation, "verify_report", refuse):
            status, sent = sample(argv(self.out, "--check-only"), reply)
        self.assertIn("no passing isolation report", str(status))
        self.assertFalse(self.out.exists())


class OneWriter(Passing):
    def test_a_second_writer_is_refused_before_any_request(self):
        with paid_requests.output_lock(self.out):
            status, sent = sample(argv(self.out), reply)
        self.assertIn("another process", str(status))
        self.assertEqual(sent, [])
        self.assertFalse(self.settings.exists())
        self.assertEqual(sample(argv(self.out), reply)[0], 0, "the lock is released after a run")


class RawFirst(Passing):
    def test_an_answer_without_token_ids_is_kept_and_marked(self):
        status, sent = sample(argv(self.out, ids=True), reply)
        self.assertIn("probe request failed", str(status))
        self.assertEqual(len(sent), 1)
        [rec] = map(json.loads, self.out.read_text().splitlines())
        self.assertEqual((rec["message"]["content"], rec["token_ids_missing"]),
                         (f"answer {sent[0]['seed']}", True))

    def test_an_empty_completion_id_list_is_refused_at_sampling(self):
        def empty(payload):
            return {**with_ids(payload), "choices": [{**with_ids(payload)["choices"][0], "token_ids": []}]}

        status, sent = sample(argv(self.out, ids=True), empty)
        self.assertIn("probe request failed", str(status))
        self.assertEqual(len(sent), 1)
        [rec] = map(json.loads, self.out.read_text().splitlines())
        self.assertTrue(rec["token_ids_missing"])
        self.assertNotIn("completion_token_ids", rec)

    def test_answers_with_token_ids_are_complete(self):
        status, sent = sample(argv(self.out, ids=True), with_ids)
        self.assertEqual((status, len(sent)), (0, SLOTS))
        for rec in map(json.loads, self.out.read_text().splitlines()):
            self.assertEqual((rec["prompt_token_ids"], rec["completion_token_ids"]), ([1, 2], [3, 4]))
            self.assertNotIn("token_ids_missing", rec)

    def test_an_unusable_body_is_kept_raw_and_its_slot_stays_open(self):
        status, sent = sample(argv(self.out), lambda payload: b"<html>proxy error</html>")
        self.assertIn("probe request failed", str(status))
        [rej] = map(json.loads, Path(str(self.out) + ".rejects.jsonl").read_text().splitlines())
        self.assertEqual(rej["raw"], "<html>proxy error</html>")
        self.assertEqual(self.out.read_text(), "")
        status, sent = sample(argv(self.out), reply)
        self.assertEqual((status, len(sent)), (0, SLOTS))


class Bounded(Passing):
    def test_persistent_errors_after_the_probe_stop_queued_requests(self):
        sent_count = []

        def probe_then_down(payload):
            sent_count.append(1)
            if len(sent_count) > 1:
                raise RuntimeError("server down")
            return reply(payload)

        status, sent = sample(argv(self.out, "--max-errors", "3"), probe_then_down)
        self.assertEqual(status, 1)
        # the probe, three failures, and at most one more already in flight (concurrency 2)
        self.assertLessEqual(len(sent), 1 + 3 + 1)
        self.assertLess(len(sent), SLOTS)
        self.assertEqual(len(slots(self.out)), 1)

    def test_jobs_are_pulled_only_as_slots_free(self):
        pulled, at_handle = [], []

        def jobs():
            for i in range(10):
                pulled.append(i)
                yield i

        def handle(job, outcome):
            at_handle.append(len(pulled))
            return False

        errors, dropped = paid_requests.dispatch(jobs(), lambda job: job, handle, 2, 3)
        self.assertEqual((errors, dropped), (0, False))
        self.assertLessEqual(max(at_handle[i] - i for i in range(10)), 2,
                             "no more than the in-flight bound is taken from the queue ahead of the answers written")
        self.assertEqual(len(pulled), 10)


    def test_a_refused_job_waits_for_requests_in_flight_and_then_stops(self):
        budget, admitted, sent, lock = [2.5], [], [], threading.Lock()

        def admit(job):  # called on the dispatcher thread, in queue order
            if budget[0] < 1:
                return False
            budget[0] -= 1  # reserved until handled
            admitted.append(job)
            return True

        def send(job):  # worker threads finish in any order, so only the set of sends is compared
            with lock:
                sent.append(job)
            return job

        def handle(job, outcome):
            budget[0] += 1 if job < 4 else 0  # the first four are refunded, later ones spend for good
            return False

        errors, dropped = paid_requests.dispatch(range(10), send, handle, 8, 3, admit)
        self.assertEqual(admitted, [0, 1, 2, 3, 4, 5],
                         "a refused job waits instead of ending the queue; once nothing is in flight and the next "
                         "job is still refused, sending stops")
        self.assertEqual(sorted(sent), admitted, "every admitted job is sent once")
        self.assertEqual((errors, dropped), (0, True))


class Guards(Passing):
    def test_max_requests_is_required(self):
        args = argv(self.out)
        i = args.index("--max-requests")
        status, sent = sample(args[:i] + args[i + 2:], reply)
        self.assertIn("--max-requests is required", str(status))
        self.assertEqual(sent, [])

    def test_a_plan_over_max_requests_is_refused(self):
        status, sent = sample(argv(self.out, max_requests=SLOTS - 1), reply)
        self.assertIn(f"plans {SLOTS} requests", str(status))
        self.assertEqual(sent, [])
        self.assertFalse(self.settings.exists())

    def test_training_sampling_needs_token_ids(self):
        base = ["--base-url", "http://stub", "--model", "stub", "--model-revision", "stub@0", "--split", "train",
                "--n", "1", "--max-requests", "100", "--out", str(self.out)]
        for extra in (["--no-token-ids"], ["--thinking", "on", "--no-token-ids"]):
            with self.subTest(extra=extra):
                status, sent = sample(base + extra, with_ids)
                self.assertIn("token ids", str(status))
                self.assertEqual(sent, [])

    def test_training_sampling_thinking_on_keeps_reasoning_and_ids_for_the_intake(self):
        def thinking(payload):
            out = with_ids(payload)
            out["choices"][0]["message"] = {"content": "\n\nmodule m; endmodule", "reasoning_content": "plan\n"}
            out["choices"][0]["token_ids"] = [5, 6, 7, 8]  # reasoning, </think> and answer: everything sampled
            out["usage"] = {"completion_tokens": 4}
            return out
        base = ["--base-url", "http://stub", "--model", "stub", "--model-revision", "stub@0", "--split", "train",
                "--n", "1", "--task-limit", "2", "--max-requests", "2", "--thinking", "on", "--out", str(self.out)]
        status, sent = sample(base, thinking)
        self.assertEqual((status, len(sent)), (0, 2))
        self.assertTrue(all(p["chat_template_kwargs"] == {"enable_thinking": True} for p in sent))
        for rec in map(json.loads, self.out.read_text().splitlines()):
            self.assertEqual(rec["message"]["reasoning_content"], "plan\n")
            self.assertEqual(rec["completion_token_ids"], [5, 6, 7, 8])
        settings = json.loads(self.settings.read_text())
        self.assertEqual((settings["chat_template_kwargs"], settings["token_ids"]), ({"enable_thinking": True}, True))
        # The intake reads the run in thinking mode, and refuses it in the thinking-off mode.
        # The intake reads a thinking-on base run only once annotate_emitted.py has added the decoded text.
        with self.assertRaisesRegex(SystemExit, "annotate_emitted.py"):
            train_intake.load(self.out, False, "hand-train", "stub@0", thinking=True)
        with self.assertRaisesRegex(SystemExit, "chat_template_kwargs"):
            train_intake.load(self.out, False, "hand-train", "stub@0")

    THINKING_RUN = ["--base-url", "http://stub", "--model", "stub", "--model-revision", "stub@0", "--split",
                    "train", "--n", "1", "--task-limit", "3", "--max-requests", "3", "--thinking", "on"]

    @staticmethod
    def thinking_reply(payload, ids=(5, 6, 7, 8), used=4, reasoning="plan\n"):
        out = with_ids(payload)
        out["choices"][0]["message"] = {"content": "\n\nmodule m; endmodule",
                                        **({"reasoning_content": reasoning} if reasoning else {})}
        out["choices"][0]["token_ids"] = list(ids)
        out["usage"] = {"completion_tokens": used}
        return out

    def test_a_thinking_probe_whose_ids_miss_the_reasoning_stops_the_run(self):
        # Ids of the answer only (2 of the 4 tokens generated): the gate could never check the reasoning.
        cases = {"answer-only ids": lambda p: self.thinking_reply(p, ids=(7, 8)),
                 "no usage count": lambda p: {**self.thinking_reply(p), "usage": {}},
                 "no reasoning returned": lambda p: self.thinking_reply(p, reasoning=None),
                 "reasoning unfinished at length": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0], "finish_reason": "length",
                     "message": {"content": None, "reasoning_content": "still thinking"}}]},
                 "empty reasoning": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0],
                     "message": {"content": "</think>module m; endmodule"}}]},
                 "only think tags as reasoning": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0],
                     "message": {"content": "<think></think>module m; endmodule"}}]},
                 "whitespace reasoning field": lambda p: self.thinking_reply(p, reasoning=" <think>\n "),
                 "cut at length after the reasoning": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0], "finish_reason": "length",
                     "message": {"content": "plan</think>module m"}}]},
                 "answer without endmodule": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0],
                     "message": {"content": "Here it is.", "reasoning_content": "plan"}}]},
                 "no answer after the reasoning": lambda p: {**self.thinking_reply(p), "choices": [{
                     **self.thinking_reply(p)["choices"][0], "message": {"content": " \n",
                                                                          "reasoning_content": "plan"}}]}}
        for name, responder in cases.items():
            with self.subTest(name):
                out = self.out.with_name(name.replace(" ", "_") + ".jsonl")
                status, sent = sample(self.THINKING_RUN + ["--out", str(out)], responder)
                self.assertIn("probe request failed", str(status))
                self.assertEqual(len(sent), 1)
                self.assertEqual(json.loads(out.read_text()).get("token_ids_missing", False),
                                 name in ("answer-only ids", "no usage count"))

    def test_a_probe_without_reasoning_does_not_block_a_corrected_rerun(self):
        status, sent = sample(self.THINKING_RUN + ["--out", str(self.out)],
                              lambda p: self.thinking_reply(p, reasoning=None))
        self.assertEqual(len(sent), 1)
        status, sent = sample(self.THINKING_RUN + ["--out", str(self.out)], self.thinking_reply)
        self.assertEqual((status, len(sent)), (0, 2))

    def test_held_out_and_eval_runs_thinking_on_are_not_held_to_the_training_check(self):
        status, sent = sample(argv(self.out, "--thinking", "on", ids=True), with_ids)  # 2 ids, usage 3, no reasoning
        self.assertEqual((status, len(sent)), (0, SLOTS))

    def test_a_resumed_thinking_run_refuses_saved_answers_whose_ids_miss_the_reasoning(self):
        seen = []

        def probe_then_garbage(payload):
            seen.append(payload)
            return self.thinking_reply(payload) if len(seen) == 1 else b"not json"
        status, sent = sample(self.THINKING_RUN + ["--out", str(self.out)], probe_then_garbage)
        self.assertEqual(len(slots(self.out)), 1)
        rec = json.loads(self.out.read_text())
        rec["completion_token_ids"] = rec["completion_token_ids"][-2:]  # an answer kept by an older sampler
        self.out.write_text(json.dumps(rec) + "\n")
        status, sent = sample(self.THINKING_RUN + ["--out", str(self.out)], self.thinking_reply)
        self.assertIn("reasoning", str(status))
        self.assertEqual(sent, [])

    def test_task_limit_spreads_over_families_and_counts_against_max_requests(self):
        train = load_taskset("hand-train")
        base = ["--base-url", "http://stub", "--model", "stub", "--model-revision", "stub@0", "--split", "train",
                "--n", "2", "--out", str(self.out)]
        status, sent = sample(base + ["--task-limit", "4", "--max-requests", "7"], with_ids)
        self.assertIn("plans 8 requests", str(status))
        status, sent = sample(base + ["--task-limit", "4", "--max-requests", "8"], with_ids)
        self.assertEqual((status, len(sent)), (0, 8))
        settings = json.loads(self.settings.read_text())
        self.assertEqual(len(settings["tasks"]), 4)
        families = {train.get(t).family for t in settings["tasks"]}
        self.assertEqual(len(families), min(4, len({t.family for t in train.tasks})))

    def test_the_documented_calibration_command_is_capped_at_its_quoted_count(self):
        text = (ROOT / "PAID_STEP.md").read_text()
        command = next(line for line in text.splitlines() if "eval/sample_completions.py" in line)
        flag = {name: int(value) for name, value in re.findall(r"--(task-limit|n|max-requests) (\d+)", command)}
        self.assertEqual(flag, {"task-limit": 16, "n": 8, "max-requests": 128})
        self.assertIn("128", text[:text.index("## Steps")])

    def test_task_limit_is_refused_on_an_eval_set(self):
        status, sent = sample(argv(self.out, "--task-limit", "2"), reply)
        self.assertIn("training set only", str(status))
        self.assertEqual(sent, [])


class Transport(unittest.TestCase):
    """A real local HTTP server: a failing POST is sent exactly once."""

    def test_a_server_error_is_one_post(self):
        posts = []

        class Fail(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                posts.append(1)
                self.send_response(500)
                self.send_header("Content-Length", "4")
                self.end_headers()
                self.wfile.write(b"boom")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Fail)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with self.assertRaisesRegex(RuntimeError, "HTTP 500: boom"):
            paid_requests.post(f"http://127.0.0.1:{server.server_port}", b"{}", 5)
        self.assertEqual(posts, [1])


class IsolationGate(unittest.TestCase):
    """Through the real isolation.verify_report with a report written here."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.report = self.tmp / "report.json"

    def write_report(self, verdict: str, digest: str):
        self.report.write_text(json.dumps({
            "verdict": {"active": verdict}, "registry_sha256": isolation.file_sha256(isolation.REGISTRY),
            "sets": [{"name": "hand-heldout", "digest": digest}]}))

    def run_hand(self) -> tuple:
        return sample(argv(self.tmp / "a.jsonl", "--isolation-report", self.report), reply)

    def test_a_hand_set_with_a_failing_report_is_refused_before_any_request(self):
        self.write_report("fail", load_taskset("hand-heldout").digest)
        status, sent = self.run_hand()
        self.assertIn("no passing isolation report", str(status))
        self.assertEqual(sent, [])

    def test_a_report_for_another_digest_is_refused(self):
        self.write_report("pass", "0" * 64)
        status, sent = self.run_hand()
        self.assertIn("no passing isolation report", str(status))
        self.assertEqual(sent, [])

    def test_a_missing_report_is_refused(self):
        status, sent = self.run_hand()
        self.assertIn("no passing isolation report", str(status))
        self.assertEqual(sent, [])

    def test_the_launcher_check_fails_on_a_failing_report(self):
        self.write_report("fail", load_taskset("hand-heldout").digest)
        with self.assertRaisesRegex(SystemExit, "no passing isolation report"), \
                contextlib.redirect_stdout(io.StringIO()):
            paid_requests.main(["--isolation-report", str(self.report)])
        with patch.object(isolation, "verify_report", lambda report, taskset: None), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(paid_requests.main(["--isolation-report", str(self.report)]), 0)

    def test_a_passing_report_lets_the_hand_set_be_sampled(self):
        # A passing report needs the whole registry roster and pinned files, so the pass is stubbed here; the gate
        # must still be asked about the hand set and this report.
        asked = []
        with patch.object(isolation, "verify_report", lambda report, taskset: asked.append((report, taskset.name))):
            status, sent = self.run_hand()
        self.assertEqual((status, len(sent)), (0, SLOTS))
        self.assertEqual(asked, [(self.report, "hand-heldout")])


if __name__ == "__main__":
    unittest.main()
