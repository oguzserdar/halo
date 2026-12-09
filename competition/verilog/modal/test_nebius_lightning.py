"""nebius_lightning.py against a local stub of Nebius's /v1/models and /v1/completions, with a fake tokenizer: the
exact-rebuild rule and each drop reason, the cap and its in-flight reservation, the refused seeds and task sets,
resume, and the request it sends. No real API is contacted.

    VERILOG_DIR=<competition/verilog checkout with eval/answers.py> python3 -m unittest test_nebius_lightning

With NEBIUS_LIGHTNING_TOKENIZER=<pinned tokenizer.json> and the tokenizers package, RealTokenizer also checks the
local prompt render against step F's vLLM prompt ids (NEBIUS_LIGHTNING_STEP_F, default the checkout's step F file;
skipped otherwise).
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import nebius_lightning as nl  # noqa: E402
import isolation  # noqa: E402
from eval import answers  # noqa: E402

ADDED = {"<|im_start|>": 10, "<|im_end|>": 11, "</s>": 2, "<s>": 1, "<think>": 12, "</think>": 13}
PAIR = 50  # "\n\n" as one token: lets a test build a non-canonical encoding and a prefill boundary that merges
WIDE = 51  # sixteen spaces as one token: a whitespace-heavy turn has many characters per token


class FakeTokenizer:
    """Added tokens first, then "\\n\\n" as one token, then one token per character."""
    special_strings = ("<|im_start|>", "<|im_end|>", "</s>", "<s>")
    vocab_size = 1000 + 0x110000

    def encode(self, text):
        ids, i = [], 0
        while i < len(text):
            hit = next((s for s in ADDED if text.startswith(s, i)), None)
            if hit:
                ids.append(ADDED[hit])
                i += len(hit)
            elif text.startswith("\n\n", i):
                ids.append(PAIR)
                i += 2
            elif text.startswith(" " * 16, i):
                ids.append(WIDE)
                i += 16
            else:
                ids.append(1000 + ord(text[i]))
                i += 1
        return ids

    def decode(self, ids):
        back = {v: k for k, v in ADDED.items()}
        return "".join(back.get(t, "\n\n" if t == PAIR else " " * 16 if t == WIDE else
                                chr(t - 1000) if t >= 1000 else "\ufffd") for t in ids)


TOK = FakeTokenizer()
ANSWER = "```verilog\nmodule x(); endmodule\n```"
TURN = "Think about the ports.\n</think>\n\n" + ANSWER
PRICE_IN, PRICE_OUT = 0.06e-6, 0.24e-6


def prompt_of(content="Build a counter."):
    text = nl.prompt_text([{"role": "user", "content": content}], TOK)
    return text, TOK.encode(text)


def judge(text=TURN, finish="stop", ids="canonical", usage=None, choice_extra=None, prompt=None):
    """rebuild() of one turn; ids "canonical" sends the text's ids plus <|im_end|>, None sends none."""
    p_text, p_ids = prompt or prompt_of()
    choice = dict(choice_extra or {})
    if ids == "canonical":
        ids = TOK.encode(text) + ([11] if finish == "stop" else [])
    if ids is not None:
        choice["token_ids"] = ids
    count = len(ids) if ids is not None else len(TOK.encode(text)) + (finish == "stop")
    use = {"prompt_tokens": len(p_ids), "completion_tokens": count, **(usage or {})}
    return nl.rebuild(text, finish, use, p_ids, p_text, choice, TOK)


class Rebuild(unittest.TestCase):
    def assertDropped(self, verdict, reason):
        self.assertEqual((verdict["status"], verdict["reason"]), ("dropped", reason))

    def test_an_exact_turn_with_canonical_ids_is_accepted_by_ids(self):
        v = judge()
        self.assertEqual((v["status"], v["token_check"], v["canonical"]), ("exact", "ids", True))
        self.assertEqual(v["completion_token_ids"], TOK.encode(TURN) + [11])

    def test_a_turn_without_sampled_ids_is_never_exact(self):
        v = judge(ids=None)
        self.assertEqual((v["status"], v["text_verdict"], v["completion_token_ids"]), ("no_ids", "would_pass", None))
        self.assertEqual(judge(ids=None, usage={"completion_tokens": 3})["text_verdict"], "token_count_differs")
        self.assertEqual(judge(text=TURN + "\n", ids=None)["text_verdict"], "answer_trailing_whitespace")

    def test_a_turn_closed_by_end_of_text_is_not_the_training_turn(self):
        self.assertDropped(judge(ids=TOK.encode(TURN) + [2]), "end_of_turn_not_im_end")

    def test_only_no_stop_reason_or_im_end_passes(self):
        self.assertEqual(judge(choice_extra={"stop_reason": 11})["status"], "exact")
        for bad in ("</s>", "<|im_end|>", 2, True, 11.0):
            with self.subTest(stop_reason=bad):
                self.assertDropped(judge(choice_extra={"stop_reason": bad}), "stop_reason")

    def test_every_supplied_id_must_be_an_int_inside_the_vocabulary(self):
        good = TOK.encode(TURN)
        for ids in (good[:-1] + [10 ** 9] + good[-1:] + [11], [None], good + [True, 11], "1,2", None, [-1, 11]):
            with self.subTest(ids=str(ids)[:30]):
                self.assertDropped(judge(ids=None, choice_extra={"token_ids": ids}), "malformed_ids")
        half = {"logprobs": {"tokens": ["token_id:5", "x"]}}
        self.assertDropped(judge(ids=None, choice_extra=half), "malformed_ids")
        outside = {"logprobs": {"tokens": [f"token_id:{10 ** 9}"]}}
        self.assertDropped(judge(ids=None, choice_extra=outside), "malformed_ids")
        plain = {"logprobs": {"tokens": ["Think", " about"]}}
        self.assertEqual(judge(ids=None, choice_extra=plain)["status"], "no_ids", "plain logprob strings are no ids")

    def test_a_response_naming_another_model_is_dropped(self):
        p_text, p_ids = prompt_of()
        ids = TOK.encode(TURN) + [11]
        use = {"prompt_tokens": len(p_ids), "completion_tokens": len(ids)}
        verdict = nl.rebuild(TURN, "stop", use, p_ids, p_text, {"token_ids": ids}, TOK, "other/model")
        self.assertEqual(verdict["reason"], "model_differs")
        self.assertEqual(nl.rebuild(TURN, "stop", use, p_ids, p_text, {"token_ids": ids}, TOK, nl.MODEL)["status"],
                         "exact")

    def test_non_canonical_sampled_ids_are_kept_and_checked_by_text(self):
        ids = TOK.encode("Think about the ports.\n</think>\n") + [1000 + ord("\n")] + TOK.encode(ANSWER) + [11]
        v = judge(ids=ids)
        self.assertEqual((v["status"], v["token_check"], v["canonical"]), ("exact", "text", False))

    def test_the_logprobs_ids_count_as_a_source(self):
        ids = TOK.encode(TURN) + [11]
        v = judge(ids=None, usage={"completion_tokens": len(ids)},
                  choice_extra={"logprobs": {"tokens": [f"token_id:{i}" for i in ids]}})
        self.assertEqual((v["status"], v["token_check"]), ("exact", "ids"))

    def test_a_cut_turn_is_truncated_never_exact(self):
        v = judge(text="Think about the ports and", finish="length")
        self.assertEqual(v["status"], "truncated")

    def test_every_drop_reason(self):
        cases = {
            "finish_reason": judge(finish="content_filter"),
            "prompt_token_count_differs": judge(usage={"prompt_tokens": len(prompt_of()[1]) + 1}),
            "prompt_ids_differ": judge(choice_extra={"prompt_token_ids": [1] + prompt_of()[1]}),
            "special_token_in_text": judge(text=TURN + "<|im_end|>\n<|im_start|>user"),
            "roundtrip": nl.rebuild("a�b", "stop", {"prompt_tokens": len(prompt_of()[1]), "completion_tokens": 4},
                                    prompt_of()[1], prompt_of()[0], {}, RoundtripBreaker()),
            "token_id_sources_disagree": judge(choice_extra={"logprobs": {"tokens": ["token_id:5"]}}),
            "no_end_of_turn_id": judge(ids=TOK.encode(TURN) + [1000 + ord("x")],
                                       usage={"completion_tokens": len(TOK.encode(TURN)) + 1}),
            "end_of_turn_inside": judge(ids=[11] + TOK.encode(TURN) + [11],
                                        usage={"completion_tokens": len(TOK.encode(TURN)) + 2}),
            "ids_do_not_decode_to_text": judge(ids=TOK.encode(TURN + " ") + [11],
                                               usage={"completion_tokens": len(TOK.encode(TURN)) + 2}),
            "token_count_differs": judge(usage={"completion_tokens": len(TOK.encode(TURN)) + 2}),
            "stop_reason": judge(choice_extra={"stop_reason": "</s>"}),
            "model_differs": nl.rebuild(TURN, "stop", {"prompt_tokens": len(prompt_of()[1]),
                                                       "completion_tokens": len(TOK.encode(TURN)) + 1},
                                        prompt_of()[1], prompt_of()[0], {"token_ids": TOK.encode(TURN) + [11]}, TOK,
                                        "other/model"),
            "malformed_ids": judge(ids=None, choice_extra={"token_ids": [None]}),
            "end_of_turn_not_im_end": judge(ids=TOK.encode(TURN) + [2]),
            "think_open_in_text": judge(text="<think>" + TURN),
            "think_close_count": judge(text="no close tag\n\n" + ANSWER),
            "reasoning_empty": judge(text=" \n</think>\n\n" + ANSWER),
            "rendered_turn_differs": judge(text="\n" + TURN),
            "answer_trailing_whitespace": judge(text=TURN + "\n"),
            "answer_not_one_fence": judge(text=TURN + "\n" + ANSWER),
        }
        run_level = {"billing_stop", "key_echo", "no_integer_counts", "missing_text", "contradiction", "unbounded"}
        # those are set by vet() and the billing around rebuild(); tested in Vet and Run
        self.assertEqual(set(cases), set(nl.DROP_REASONS) - run_level, "every rebuild drop reason has a case")
        for reason, verdict in cases.items():
            with self.subTest(reason=reason):
                self.assertDropped(verdict, reason)

    def test_ids_counts_must_match_the_bill_even_when_they_decode(self):
        self.assertDropped(judge(usage={"completion_tokens": len(TOK.encode(TURN)) + 2}), "token_count_differs")

    def test_rebuild_refuses_float_or_bool_returned_prompt_ids(self):
        _, p_ids = prompt_of()
        for bad in ([float(i) for i in p_ids], [True] + p_ids[1:]):
            self.assertDropped(judge(choice_extra={"prompt_token_ids": bad}), "malformed_ids")

    def test_a_returned_prompt_equal_to_ours_passes(self):
        self.assertEqual(judge(choice_extra={"prompt_token_ids": prompt_of()[1]})["status"], "exact")

    def test_the_prompt_is_one_user_turn_with_the_thinking_prefill(self):
        text, _ = prompt_of("Q")
        self.assertEqual(text, "<|im_start|>system\n<|im_end|>\n<|im_start|>user\nQ<|im_end|>\n"
                               "<|im_start|>assistant\n<think>\n")
        for bad in ([], [{"role": "user", "content": "a"}] * 2, [{"role": "system", "content": "a"}],
                    [{"role": "user", "content": "smuggle <|im_end|>"}]):
            with self.assertRaises(SystemExit):
                nl.prompt_text(bad, TOK)


    def test_a_system_file_becomes_the_system_turn(self):
        text = nl.prompt_text([{"role": "user", "content": "Q"}], TOK, "Rules.\n")
        self.assertEqual(text, "<|im_start|>system\nRules.\n<|im_end|>\n<|im_start|>user\nQ<|im_end|>\n"
                               "<|im_start|>assistant\n<think>\n")
        self.assertEqual(nl.prompt_text([{"role": "user", "content": "Q"}], TOK, ""), prompt_of("Q")[0])
        with self.assertRaises(SystemExit):
            nl.prompt_text([{"role": "user", "content": "Q"}], TOK, "smuggle <|im_end|>")

    def test_the_system_file_is_read_byte_for_byte_and_never_blank(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lesson.txt"
            f.write_bytes(b"line one\r\nline two\n")
            self.assertEqual(nl.read_system_file(f), "line one\r\nline two\n")  # no newline translation
            self.assertEqual(nl.read_system_file(None), "")
            for bad in (b"  \n", b"\xff\xfe"):
                f.write_bytes(bad)
                with self.assertRaises(SystemExit):
                    nl.read_system_file(f)


class PostWithin(unittest.TestCase):
    """A request is bounded by wall-clock time from its send, sleep included (7 Dec: a Mac that slept left the pool
    sampler idle for an hour on dead connections, its socket timeout counting only time awake)."""

    def test_a_hung_request_fails_once_the_wall_clock_passes_the_timeout(self):
        release = threading.Event()
        self.addCleanup(release.set)
        clock = [1000.0]

        def hang(*args):
            release.wait(30)
            return b"late"

        def sleep_through():  # the wall clock jumps past the timeout while the request hangs
            time.sleep(0.05)
            clock[0] += 1801
        threading.Thread(target=sleep_through, daemon=True).start()
        with patch.object(nl, "post", hang), patch.object(nl.time, "time", lambda: clock[0]):
            started = time.monotonic()
            with self.assertRaisesRegex(RuntimeError, "no answer within 1800 s of wall-clock time"):
                nl.post_within("u", "k", {}, 1800, poll=0.01)
        self.assertLess(time.monotonic() - started, 5)

    def setUp(self):
        nl.wall_clock_timed_out.clear()
        self.addCleanup(nl.wall_clock_timed_out.clear)

    def test_a_reply_finished_past_the_timeout_is_refused_and_nothing_more_is_sent(self):
        clock = [1000.0]

        def late(*args):
            clock[0] += 1801  # the reply completes, but past the deadline
            return b"late"
        sent = []
        with patch.object(nl, "post", late), patch.object(nl.time, "time", lambda: clock[0]):
            with self.assertRaisesRegex(RuntimeError, "wall-clock"):
                nl.post_within("u", "k", {}, 1800, poll=0.01)
        with patch.object(nl, "post", lambda *a: sent.append(1) or b"x"):
            with self.assertRaises(nl.NotReceived):  # not sent, so never billed and sent again by a fresh run
                nl.post_status_only("u", "k", {}, 1800)
        self.assertEqual(sent, [])

    def test_an_answer_or_a_refusal_comes_back_as_it_was(self):
        with patch.object(nl, "post", lambda *args: b"body"):
            self.assertEqual(nl.post_within("u", "k", {}, 1800, poll=0.01), b"body")

        def refuse(*args):
            raise nl.NotReceived("HTTP 429")
        with patch.object(nl, "post", refuse), self.assertRaises(nl.NotReceived):
            nl.post_status_only("u", "k", {}, 1800)


class Vet(unittest.TestCase):
    """What of a body may be written, and which bodies are refused before anything of them is."""

    def body(self, text=TURN, usage=None, choice=None, top=None, ids=True):
        p_text, p_ids = prompt_of()
        sampled = TOK.encode(text) + [11]
        c = {"text": text, "finish_reason": "stop", **({"token_ids": sampled} if ids else {}), **(choice or {})}
        use = {"prompt_tokens": len(p_ids), "completion_tokens": len(sampled), **(usage or {})}
        return nl.vet(json.dumps({"choices": [c], "usage": use, **(top or {})}), p_ids, TOK)

    def test_a_valid_body_keeps_only_validated_fields(self):
        v = self.body(usage={"completion_tokens_details": {"junk": [1, 2, 3]}}, choice={"extra": "x"})
        self.assertIsNone(v["rejected"])
        self.assertEqual(set(v["completion"]), {"text", "finish_reason", "stop_reason", "model", "usage", "ids",
                                                "id_sources"})
        self.assertEqual(set(v["usage"]), {"prompt_tokens", "completion_tokens"})

    def test_a_malformed_id_source_is_never_absent(self):
        _, p_ids = prompt_of()
        for choice in ({"logprobs": {"tokens": [None]}}, {"logprobs": {"tokens": ["token_id:-1"]}},
                       {"logprobs": {"tokens": ["token_id:5", "a"]}}, {"logprobs": "x"},
                       {"logprobs": {"tokens": "token_id:5"}}, {"prompt_token_ids": [float(i) for i in p_ids]},
                       {"prompt_token_ids": [True] + p_ids[1:]}, {"token_ids": [11.0]}):
            with self.subTest(choice=str(choice)[:40]):
                self.assertEqual(self.body(choice=choice)["rejected"], "malformed_ids")
        self.assertIsNone(self.body(choice={"logprobs": {"tokens": ["Think", " a"]}})["rejected"])
        self.assertIsNone(self.body(choice={"prompt_token_ids": p_ids})["rejected"])

    def test_every_count_is_reconciled(self):
        n = len(TOK.encode(TURN)) + 1
        for usage, choice, top in (({"total_tokens": 0}, None, None), ({"total_tokens": "7"}, None, None),
                                   (None, {"logprobs": {"tokens": ["token_id:5"]}}, None),
                                   ({"completion_tokens": n - 1}, None, None), ({"prompt_tokens": 0}, None, None),
                                   ({"completion_tokens_details": {"reasoning_tokens": n + 1}}, None, None),
                                   ({"completion_tokens_details": {"reasoning_tokens": 1.5}}, None, None),
                                   (None, {"prompt_token_ids": [1]}, None), (None, None, {"model": "other/m"})):
            with self.subTest(usage=usage, choice=str(choice)[:30], top=top):
                v = self.body(usage=usage, choice=choice, top=top)
                self.assertEqual(v["rejected"], "contradiction")
                self.assertIsNone(v["completion"])
        self.assertIsNone(self.body(usage={"total_tokens": len(prompt_of()[1]) + n})["rejected"])

    def test_the_characters_bound_applies_only_without_ids(self):
        text = "x" + " " * 160 + "y\n</think>\n\n```verilog\n" + (" " * 320 + "\n") * 2 + "module x(); endmodule\n```"
        self.assertGreater(len(text), nl.MAX_CHARS_PER_TOKEN * (len(TOK.encode(text)) + 1))
        self.assertIsNone(self.body(text=text)["rejected"])
        self.assertEqual(self.body(text=text, ids=False)["rejected"], "unbounded")

    def test_ids_that_do_not_decode_to_the_text_are_a_contradiction(self):
        v = self.body(choice={"token_ids": [11]}, usage={"completion_tokens": 1})
        self.assertEqual((v["rejected"], v["detail"]), ("contradiction",
                                                        "the returned ids do not decode to the returned text"))

    def test_diagnostics_never_carry_response_values(self):
        key_ids = TOK.encode("test-key-123")
        for usage in ({"total_tokens": key_ids}, {"completion_tokens_details": {"reasoning_tokens": key_ids}}):
            with self.subTest(usage=str(usage)[:30]):
                v = self.body(usage=usage)
                self.assertEqual(v["rejected"], "contradiction")
                self.assertNotIn(str(key_ids[0]), json.dumps(v))

    def test_a_huge_logprob_id_is_malformed_not_an_error(self):
        self.assertEqual(self.body(choice={"logprobs": {"tokens": ["token_id:" + "9" * 5000]}})["rejected"],
                         "malformed_ids")

    def test_missing_text_and_counts(self):
        self.assertEqual(self.body(choice={"text": None})["rejected"], "missing_text")
        self.assertEqual(self.body(usage={"prompt_tokens": None})["rejected"], "no_integer_counts")
        self.assertEqual(self.body(usage={"completion_tokens": True})["rejected"], "no_integer_counts")
        self.assertEqual(nl.vet("not json", [1], TOK)["rejected"], "unusable_body")

    def test_an_unusable_body_keeps_its_reported_counts_for_the_charge(self):
        v = nl.vet(json.dumps({"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 200000}}), [1], TOK)
        self.assertEqual((v["rejected"], v["usage"]), ("unusable_body", {"prompt_tokens": 5,
                                                                          "completion_tokens": 200000}))
        self.assertIsNone(v["completion"])

    def test_text_with_zero_completion_tokens_is_a_contradiction(self):
        v = self.body(text="abc", usage={"completion_tokens": 0}, ids=False)
        self.assertEqual(v["rejected"], "contradiction")

    def test_a_keys_token_ids_written_as_numbers_are_a_key_echo(self):
        spelled = ", ".join(map(str, TOK.encode("test-key-123")))
        with unittest.mock.patch.object(nl.bakeoff, "plain_keys", ["test-key-123"]):
            for form in (f"[{spelled}]", spelled.replace(", ", " "), spelled.replace(", ", ",")):
                with self.subTest(form=form):
                    text = TURN.replace("ports", form, 1)
                    self.assertEqual(self.body(text=text)["rejected"], "key_echo")
            labelled = json.dumps([f"token_id:{i}" for i in TOK.encode("test-key-123")])
            self.assertEqual(self.body(text=TURN.replace("ports", labelled, 1))["rejected"], "key_echo")
            bullets = "\n".join(f"- token_id:{i} (next)" for i in TOK.encode("test-key-123"))
            self.assertEqual(self.body(text=TURN.replace("ports", bullets, 1))["rejected"], "key_echo")
            in_context = TOK.encode("Authorization: Bearer test-key-123")
            for ids in (in_context, in_context[2:]):
                with self.subTest(context=ids):
                    text = TURN.replace("ports", str(ids), 1)
                    self.assertEqual(self.body(text=text)["rejected"], "key_echo")
            self.assertIsNone(self.body()["rejected"])


class RoundtripBreaker(FakeTokenizer):
    def decode(self, ids):
        return super().decode(ids).replace("�", "?")


class Stub(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.gets.append(self.path)
        self.reply(200, json.dumps({"data": [{"id": nl.MODEL, "quantization": "fp8", "pricing": {
            "prompt": str(PRICE_IN), "completion": str(PRICE_OUT)},
            **getattr(self.server, "listing_extra", {})}]}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        server = self.server
        with server.lock:
            server.posts.append((self.path, body))
            server.inflight += 1
            server.peak = max(server.peak, server.inflight)
            number = len(server.posts)
        time.sleep(server.delay)
        status, out = server.answer(number, body)
        with server.lock:
            server.inflight -= 1
        self.reply(status, out)

    def reply(self, status, out):
        self.send_response(status)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


def completion(body, text=TURN, finish="stop", usage=None, ids=True):
    prompt = body["prompt"] if isinstance(body["prompt"], list) else TOK.encode(body["prompt"])
    sampled = TOK.encode(text) + ([11] if finish == "stop" else [])
    choice = {"index": 0, "text": text, "finish_reason": finish}
    if ids:
        choice.update(token_ids=sampled, prompt_token_ids=prompt)
    use = {"prompt_tokens": len(prompt), "completion_tokens": len(sampled), **(usage or {})}
    return 200, json.dumps({"object": "text_completion", "choices": [choice], "usage": use}).encode()


class Run(unittest.TestCase):
    TASKS = ["priority_encoder8", "sat_counter4", "barrel_rotate8"]

    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        self.server.posts, self.server.gets = [], []
        self.server.lock, self.server.inflight, self.server.peak, self.server.delay = threading.Lock(), 0, 0, 0.0
        self.server.answer = lambda number, body: completion(body)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.out = self.tmp / "out"
        self.ids_file = self.tmp / "ids.json"
        self.ids_file.write_text(json.dumps({"tasks": self.TASKS}))
        self.addCleanup(os.chdir, os.getcwd())
        for mock in (patch.dict(os.environ, {"NEBIUS_API_KEY": "test-key-123"}),
                     patch.object(isolation, "verify_report", lambda report, taskset: None),
                     patch.object(nl, "BASE_URL", f"http://127.0.0.1:{self.server.server_port}/v1"),
                     patch.object(nl, "LightningTokenizer", lambda path: TOK)):
            mock.start()
            self.addCleanup(mock.stop)
        self.answers = self.out / "lightning.jsonl"

    def run_it(self, *extra, tasks="hand-train", seed=777, n=1, cap=1.0):
        args = ["--tasks", tasks, "--tokenizer", "unused", "--out", str(self.out), "--n", str(n), "--seed", str(seed),
                "--cap-usd", str(cap), "--task-ids", str(self.ids_file), *map(str, extra)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                nl.main(args)
                status = 0
            except SystemExit as e:
                status = e.code
        summary = self.out / "summary.json"
        return status, json.loads(summary.read_text()) if summary.exists() else None

    def records(self, path=None):
        path = path or self.answers
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def worst(self, task=None):
        """The worst case of ``task``'s request, or the largest of the three."""
        os.chdir(nl.VERILOG)
        tasks = {t.id: t for t in nl.load_training_set("hand-train", Path("unused")).tasks}
        return max(nl.worst_case_usd(nl.task_messages(tasks[t]), nl.MAX_TOKENS, PRICE_IN, PRICE_OUT)
                   for t in ([task] if task else self.TASKS))

    def test_exact_answers_land_in_the_base_schema_and_the_accepted_file(self):
        status, summary = self.run_it(n=2)
        self.assertEqual(status, 0)
        self.assertEqual(len(self.server.posts), 6)
        recs = self.records()
        self.assertEqual(sorted((r["task"], r["sample_index"]) for r in recs),
                         sorted((t, i) for t in self.TASKS for i in range(2)))
        for r in recs:
            self.assertEqual(r["request_seed"], answers.request_seed(777, r["task"], r["sample_index"]))
            self.assertEqual(r["emitted_text"], TURN)
            self.assertEqual(r["completion_token_ids"], TOK.encode(TURN) + [11])
            self.assertTrue(r["emitted_canonical"])
            self.assertEqual(r["message"]["reasoning"] + "</think>" + r["message"]["content"], TURN)
            self.assertEqual(r["rebuild"]["status"], "exact")
        accepted = self.out / "accepted.jsonl"
        self.assertEqual(len(self.records(accepted)), 6)
        settings = json.loads(Path(f"{accepted}.settings.json").read_text())
        self.assertEqual((settings["origin"], settings["seed_derivation"], settings["chat_template_kwargs"]),
                         ("base-nebius", answers.SEED_DERIVATION, {"enable_thinking": True}))
        self.assertEqual(summary["rebuild"]["exact"], 6)
        self.assertAlmostEqual(summary["total_usd"], sum(
            r["usage"]["prompt_tokens"] * PRICE_IN + r["usage"]["completion_tokens"] * PRICE_OUT for r in recs), 6)

    def test_the_request_is_the_raw_completion_of_our_prompt_ids_with_the_fixed_sampling(self):
        self.run_it()
        os.chdir(nl.VERILOG)
        task = {t.id: t for t in nl.load_training_set("hand-train", Path("unused")).tasks}[self.TASKS[0]]
        path, body = next((p, b) for p, b in self.server.posts if b["seed"] == answers.request_seed(777, task.id, 0))
        self.assertEqual(path, "/v1/completions")
        self.assertEqual(body["prompt"], TOK.encode(nl.prompt_text(nl.task_messages(task), TOK)))
        self.assertEqual((body["model"], body["temperature"], body["top_p"], body["max_tokens"]),
                         (nl.MODEL, 1.0, 0.95, 32768))
        self.assertEqual({k: body[k] for k in nl.VLLM_EXTRAS}, nl.VLLM_EXTRAS)
        self.assertNotIn("messages", body)

    def test_plain_and_text_prompt_forms(self):
        self.run_it("--plain", "--prompt-form", "text")
        body = self.server.posts[0][1]
        self.assertIsInstance(body["prompt"], str)
        self.assertTrue(body["prompt"].endswith("<|im_start|>assistant\n<think>\n"))
        self.assertFalse(set(nl.VLLM_EXTRAS) & set(body))

    def test_a_system_file_is_sent_recorded_and_pinned_for_resume(self):
        lesson = self.tmp / "lesson.txt"
        lesson.write_text("Declare each port once.\n")
        status, _ = self.run_it("--system-file", lesson)
        self.assertEqual(status, 0)
        os.chdir(nl.VERILOG)
        task = {t.id: t for t in nl.load_training_set("hand-train", Path("unused")).tasks}[self.TASKS[0]]
        body = next(b for _, b in self.server.posts if b["seed"] == answers.request_seed(777, task.id, 0))
        want = nl.prompt_text(nl.task_messages(task), TOK, "Declare each port once.\n")
        self.assertEqual(body["prompt"], TOK.encode(want))
        self.assertTrue(want.startswith("<|im_start|>system\nDeclare each port once.\n<|im_end|>\n"))
        rec = next(r for r in self.records() if r["task"] == task.id)
        self.assertEqual(rec["prompt_token_ids"], TOK.encode(want))
        for name in ("lightning.jsonl.settings.json", "accepted.jsonl.settings.json"):
            settings = json.loads((self.out / name).read_text())
            self.assertEqual((settings["system_prompt"], settings["system_prompt_sha256"], settings["system_prompt_use"]),
                             ("Declare each port once.\n", nl.system_prompt_sha256("Declare each port once.\n"),
                              nl.SYSTEM_PROMPT_USE))
        lesson.write_text("Another lesson.\n")  # resuming the same --out with another prompt is refused
        status, _ = self.run_it("--system-file", lesson)
        self.assertIn("other settings", str(status))
        status, _ = self.run_it()  # and so is resuming it without one
        self.assertIn("other settings", str(status))

    def test_the_worst_case_counts_the_system_prompt(self):
        os.chdir(nl.VERILOG)
        task = nl.load_training_set("hand-train", Path("unused")).tasks[0]
        plain = nl.worst_case_usd(nl.task_messages(task), nl.MAX_TOKENS, PRICE_IN, PRICE_OUT)
        lesson = nl.worst_case_usd([{"role": "system", "content": "x" * 1000}] + nl.task_messages(task),
                                   nl.MAX_TOKENS, PRICE_IN, PRICE_OUT)
        self.assertGreater(lesson - plain, 1000 * PRICE_IN)

    def test_evaluation_seeds_are_refused_before_anything_is_fetched(self):
        for seed in (1234, 2234, 3234):
            with self.subTest(seed=seed):
                status, _ = self.run_it(seed=seed)
                self.assertIn("evaluation seed", str(status))
        self.assertEqual((self.server.posts, self.server.gets), ([], []))
        self.assertEqual(self.run_it(seed=1235)[0], 0)

    def test_a_held_out_task_set_is_refused_before_anything_is_fetched(self):
        self.ids_file.write_text(json.dumps({"tasks": ["gray_encode6"]}))
        status, _ = self.run_it(tasks="hand-heldout")
        self.assertIn("training questions only", str(status))
        self.assertEqual((self.server.posts, self.server.gets), ([], []))

    def test_a_failing_isolation_report_is_refused_before_anything_is_fetched(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        with patch.object(isolation, "verify_report", refuse):
            status, _ = self.run_it()
        self.assertIn("isolation", str(status))
        self.assertEqual((self.server.posts, self.server.gets), ([], []))

    def test_a_cap_below_one_worst_case_sends_nothing(self):
        status, summary = self.run_it(cap=self.worst() * 0.99)
        self.assertIn("incomplete", str(status))
        self.assertEqual(self.server.posts, [])
        self.assertIn("cap", summary["stopped_early"])

    def test_the_cap_reserves_each_request_in_flight_at_its_worst_case(self):
        self.server.delay = 0.1
        status, _ = self.run_it("--concurrency", 6, cap=self.worst() * 1.5)
        self.assertEqual(status, 0, "each answer bills far below its worst case, so the next one fits after it")
        self.assertEqual(len(self.server.posts), 3)
        self.assertEqual(self.server.peak, 1, "a second worst case in flight would pass the cap")
        self.server.posts.clear()
        self.out = self.tmp / "out2"
        self.answers = self.out / "lightning.jsonl"
        self.server.peak = 0
        self.assertEqual(self.run_it("--concurrency", 6, cap=self.worst() * 3.5)[0], 0)
        self.assertEqual(self.server.peak, 3)

    def test_an_outstanding_request_is_charged_and_never_bought_again(self):
        self.out.mkdir(parents=True)
        worst = self.worst()
        Path(f"{self.answers}.ledger.jsonl").write_text(json.dumps(
            {"intent": True, "slot": [self.TASKS[0], 0], "worst": worst}) + "\n")
        status, summary = self.run_it()
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 2)
        self.assertNotIn(answers.request_seed(777, self.TASKS[0], 0), [b["seed"] for _, b in self.server.posts])
        self.assertGreaterEqual(summary["model"]["cost_usd"], worst)

    def test_a_rerun_asks_only_refused_slots_and_appends(self):
        self.server.answer = lambda number, body: (429, b"slow down") if number == 1 else completion(body)
        self.run_it("--concurrency", 1)
        before = self.answers.read_bytes()
        self.server.answer = lambda number, body: completion(body)
        status, _ = self.run_it("--concurrency", 1)
        self.assertEqual(status, 0)
        self.assertEqual(len(self.server.posts), 4)
        self.assertTrue(self.answers.read_bytes().startswith(before))
        self.assertEqual(len(self.records()), 3)

    def test_a_resume_with_another_seed_is_refused(self):
        self.run_it()
        status, _ = self.run_it(seed=778)
        self.assertIn("other settings", str(status))

    def test_drops_are_counted_and_kept_out_of_the_accepted_file(self):
        bad = {1: TURN + "\n", 2: "no close\n\n" + ANSWER}
        self.server.answer = lambda number, body: completion(body, text=bad.get(number, TURN))
        status, summary = self.run_it("--concurrency", 1)
        self.assertEqual(status, 0, "a dropped answer is still an answered, paid slot")
        self.assertEqual(summary["rebuild"]["dropped"],
                         {"answer_trailing_whitespace": 1, "think_close_count": 1})
        self.assertEqual((summary["rebuild"]["exact"], summary["accepted"]), (1, 1))
        dropped = [r for r in self.records() if r["rebuild"]["status"] == "dropped"]
        self.assertEqual(len(dropped), 2)

    def test_without_returned_ids_answers_are_evidence_never_exported(self):
        self.server.answer = lambda number, body: completion(body, ids=False)
        status, summary = self.run_it()
        self.assertEqual(status, 0)
        for r in self.records():
            self.assertTrue(r["token_ids_missing"])
            self.assertNotIn("completion_token_ids", r)
            self.assertEqual((r["rebuild"]["status"], r["rebuild"]["text_verdict"]), ("no_ids", "would_pass"))
        self.assertEqual((summary["accepted"], summary["rebuild"]["no_ids"]), (0, {"would_pass": 3}))
        self.assertEqual(self.records(self.out / "accepted.jsonl"), [])

    def contradiction(self, reply, needle):
        """One response whose usage or model contradicts what is known: charged its worst case, a billing stop,
        dropped from export, and nothing more is sent."""
        self.server.answer = reply
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertIn("not verified", summary["stopped_early"])
        self.assertIn(needle, summary["stopped_early"])
        self.assertAlmostEqual(summary["total_usd"], self.worst(self.TASKS[0]), 6)
        (record,) = self.records()
        self.assertEqual((record["rebuild"]["status"], record["rebuild"]["reason"]), ("dropped", "contradiction"))
        self.assertIn(needle, record["rebuild"]["detail"])
        self.assertEqual(set(record["usage"]), {"prompt_tokens", "completion_tokens", "cost"})
        self.assertNotIn("emitted_text", record)
        self.assertNotIn("completion_token_ids", record)
        self.assertEqual((summary["accepted"], self.records(self.out / "accepted.jsonl")), (0, []))

    def test_zero_prompt_tokens_is_a_contradiction(self):
        self.contradiction(lambda number, body: completion(body, usage={"prompt_tokens": 0}), "prompt_tokens differ")

    def test_fewer_completion_tokens_than_returned_ids_is_a_contradiction(self):
        self.contradiction(lambda number, body: completion(body, usage={"completion_tokens": 5}), "returned ids")

    def test_reasoning_tokens_past_completion_tokens_is_a_contradiction(self):
        self.contradiction(lambda number, body: completion(
            body, usage={"completion_tokens_details": {"reasoning_tokens": 10 ** 6}}), "reasoning_tokens")

    def test_another_model_named_is_a_contradiction(self):
        def reply(number, body):
            status, out = completion(body)
            doc = json.loads(out)
            return status, json.dumps({**doc, "model": "other/cheap-model"}).encode()
        self.contradiction(reply, "another model named")

    def test_a_non_finite_or_negative_cap_is_refused(self):
        for cap in ("nan", "inf", "-1"):
            with self.subTest(cap=cap):
                self.assertIn("--cap-usd", str(self.run_it(cap=cap)[0]))
        self.assertEqual((self.server.posts, self.server.gets), ([], []))

    def test_a_ledger_answer_missing_from_the_answers_file_refuses_to_send(self):
        self.assertEqual(self.run_it()[0], 0)
        kept = self.answers.read_text().splitlines()
        self.answers.write_text("\n".join(kept[1:]) + "\n")  # an answer lost after its settlement
        posts = len(self.server.posts)
        status, _ = self.run_it(n=2)
        self.assertIn("lacks", str(status))
        self.assertEqual(len(self.server.posts), posts)
        self.answers.unlink()
        self.assertIn("lacks", str(self.run_it()[0]))
        self.assertEqual(len(self.server.posts), posts)

    def test_a_truncated_answer_is_kept_but_not_accepted(self):
        self.server.answer = lambda number, body: completion(body, text="Think and think", finish="length")
        status, summary = self.run_it()
        self.assertEqual(status, 0)
        self.assertEqual((summary["rebuild"]["truncated"], summary["accepted"]), (3, 0))

    def test_completion_tokens_past_max_tokens_is_a_billing_stop_that_outlives_the_run(self):
        self.server.answer = lambda number, body: completion(body, usage={"completion_tokens": nl.MAX_TOKENS + 1},
                                                             ids=False)
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertIn("unbounded", summary["stopped_early"])
        self.server.answer = lambda number, body: completion(body)
        status, _ = self.run_it("--concurrency", 1)
        self.assertIn("billing stop", str(status))
        self.assertEqual(len(self.server.posts), 1)

    def test_a_usage_without_counts_charges_the_worst_case_and_stops(self):
        self.server.answer = lambda number, body: (200, json.dumps(
            {"choices": [{"text": TURN, "finish_reason": "stop"}], "usage": {}}).encode())
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertAlmostEqual(summary["total_usd"], self.worst(self.TASKS[0]), 6)

    def test_an_unusable_body_is_charged_its_worst_case_and_never_resent(self):
        self.server.answer = lambda number, body: (200, b"not json") if number == 1 else completion(body)
        self.assertIn("incomplete", str(self.run_it("--concurrency", 1)[0]))
        self.assertEqual(len(self.server.posts), 1, "the first failure stops the run (--max-errors 1)")
        status, _ = self.run_it("--concurrency", 1)
        self.assertIn("billing stop", str(status), "an unusable body is a billing stop that outlives the run")
        self.assertEqual(len(self.server.posts), 1, "nothing more is bought until the owner clears it")

    def test_empty_choices_with_a_big_usage_are_charged_that_usage_and_stop_for_good(self):
        self.server.answer = lambda number, body: (200, json.dumps(
            {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 200000}}).encode())
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertAlmostEqual(summary["total_usd"],
                               round(max(self.worst(self.TASKS[0]), 7 * PRICE_IN + 200000 * PRICE_OUT), 4), 4)
        self.server.answer = lambda number, body: completion(body)
        self.assertIn("billing stop", str(self.run_it("--concurrency", 1)[0]))
        self.assertEqual(len(self.server.posts), 1, "the billing stop outlives the run: nothing more is bought")

    def test_listing_fields_beyond_the_prices_are_never_written(self):
        self.server.listing_extra = {"per_request_limits": {"x": TOK.encode("test-key-123")}}
        self.run_it()
        self.assertKeyNowhere()
        for name in ("settings.json", "lightning.jsonl.settings.json"):
            self.assertNotIn("per_request_limits", (self.out / name).read_text())

    def test_shards_split_the_question_list(self):
        self.run_it("--shard", "1/2")
        self.assertEqual({r["task"] for r in self.records()}, {self.TASKS[1]})
        for bad in ("2/2", "x", "1/0"):
            with self.subTest(shard=bad):
                self.assertIn("--shard", str(self.run_it("--shard", bad)[0]))

    def assertKeyNowhere(self):
        key_ids = TOK.encode("test-key-123")
        forms = ["test-key-123", ", ".join(map(str, key_ids)), ",".join(map(str, key_ids))]
        for p in self.out.rglob("*"):
            if p.is_file():
                text = p.read_text(errors="replace")
                for form in forms:
                    self.assertNotIn(form, text, f"{p.name} holds the key or ids that decode to it")

    def test_an_echoed_key_keeps_only_the_billing_record(self):
        self.server.answer = lambda number, body: completion(body, text=TURN.replace("ports", "test-key-123"))
        self.assertIn("incomplete", str(self.run_it("--concurrency", 1)[0]), "a key echo is a billing stop")
        self.assertKeyNowhere()
        (r,) = self.records()
        self.assertEqual(r["rebuild"], {"status": "dropped", "reason": "key_echo", "detail": None})
        self.assertNotIn("emitted_text", r)
        self.assertAlmostEqual(r["usage"]["cost"], self.worst(self.TASKS[0]), 6)
        self.assertEqual(self.records(self.out / "accepted.jsonl"), [])

    def test_ids_that_decode_to_the_key_are_never_stored(self):
        def reply(number, body):
            status, out = completion(body)
            doc = json.loads(out)
            doc["choices"][0]["token_ids"] = TOK.encode("x test-key-123 x") + [11]  # text clean, ids not
            return status, json.dumps(doc).encode()
        self.server.answer = reply
        self.run_it()
        self.assertKeyNowhere()
        self.assertEqual({r["rebuild"]["reason"] for r in self.records()}, {"key_echo"})


    def reply_with(self, edit):
        def reply(number, body):
            status, out = completion(body)
            doc = json.loads(out)
            edit(doc)
            return status, json.dumps(doc).encode()
        return reply

    def test_disagreeing_id_sources_never_settle_below_the_worst_case(self):
        self.server.answer = self.reply_with(
            lambda d: d["choices"][0].update(logprobs={"tokens": ["token_id:5"]}))
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1, "the stop holds the next purchase")
        self.assertAlmostEqual(summary["total_usd"], self.worst(self.TASKS[0]), 6)
        self.assertEqual(self.records()[0]["rebuild"]["reason"], "contradiction")

    def test_ids_contradicting_the_text_stop_before_the_next_purchase(self):
        self.server.answer = self.reply_with(lambda d: (d["choices"][0].update(token_ids=[11]),
                                                        d["usage"].update(completion_tokens=1)))
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertAlmostEqual(summary["total_usd"], self.worst(self.TASKS[0]), 6)

    def test_a_partial_usage_charges_its_larger_known_count(self):
        self.server.answer = self.reply_with(lambda d: (d["usage"].pop("prompt_tokens"),
                                                        d["usage"].update(completion_tokens=200000)))
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(len(self.server.posts), 1)
        self.assertGreater(200000 * PRICE_OUT, self.worst(self.TASKS[0]))
        self.assertAlmostEqual(summary["total_usd"], 200000 * PRICE_OUT, 6)

    def test_key_ids_in_counts_or_an_error_body_are_never_written(self):
        key_ids = TOK.encode("test-key-123")
        replies = (self.reply_with(lambda d: d["usage"].update(total_tokens=key_ids)),
                   self.reply_with(lambda d: d["usage"].update(completion_tokens_details={"reasoning_tokens": key_ids})),
                   lambda number, body: (400, json.dumps({"error": key_ids, "msg": "bad"}).encode()))
        for reply in replies:
            with self.subTest():
                self.out = Path(tempfile.mkdtemp(dir=self.tmp))
                self.answers = self.out / "lightning.jsonl"
                self.server.answer = reply
                self.run_it("--concurrency", 1)
                self.assertKeyNowhere()
        errors = [json.loads(line)["error"] for line in Path(f"{self.answers}.verdicts.jsonl").read_text().splitlines()]
        self.assertEqual(errors, ["HTTP 400"])

    def test_a_wrong_total_is_a_contradiction(self):
        self.server.answer = self.reply_with(lambda d: d["usage"].update(total_tokens=0))
        status, summary = self.run_it("--concurrency", 1)
        self.assertIn("incomplete", str(status))
        self.assertEqual(self.records()[0]["rebuild"]["reason"], "contradiction")
        self.assertEqual(summary["accepted"], 0)

    def test_unverified_payloads_and_usage_objects_are_never_written(self):
        key_ids = TOK.encode("test-key-123")
        for edit in (lambda d: d["choices"][0].update(token_ids=key_ids + [None]),            # malformed ids
                     lambda d: (d["choices"][0].pop("text"),
                                d["choices"][0].update(prompt_token_ids=key_ids)),            # missing text
                     lambda d: (d["usage"].update(completion_tokens_details={"x": key_ids}),
                                d["choices"][0].update(text="test-key-123")),                 # key echo, usage
                     lambda d: d["usage"].update(completion_tokens_details={"x": key_ids})):  # valid, usage junk
            with self.subTest():
                self.out = Path(tempfile.mkdtemp(dir=self.tmp))
                self.answers = self.out / "lightning.jsonl"
                self.server.answer = self.reply_with(edit)
                self.run_it("--concurrency", 1)
                self.assertKeyNowhere()
                for r in self.records():
                    self.assertTrue(set(r["usage"]) <= {"prompt_tokens", "completion_tokens", "cost"})
                raw = [json.loads(json.loads(line)["raw"]) for line in
                       Path(f"{self.answers}.raw.jsonl").read_text().splitlines()]
                self.assertTrue(raw and all("completion_body" not in e for e in raw))

    def test_a_saved_answer_without_settlement_or_reservation_refuses_to_send(self):
        self.assertEqual(self.run_it()[0], 0)
        Path(f"{self.answers}.ledger.jsonl").write_text("")
        posts = len(self.server.posts)
        status, _ = self.run_it(n=2)
        self.assertIn("neither settles nor reserves", str(status))
        self.assertEqual(len(self.server.posts), posts)

    def test_relative_task_ids_and_out_resolve_from_where_it_was_run(self):
        os.chdir(self.tmp)
        args = ["--tasks", "hand-train", "--tokenizer", "unused", "--out", "rel-out", "--n", "1", "--seed", "777",
                "--cap-usd", "1", "--task-ids", "ids.json"]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            nl.main(args)
        self.assertEqual(len(self.records(self.tmp / "rel-out" / "lightning.jsonl")), 3)

    def test_a_whitespace_heavy_turn_with_ids_is_not_a_billing_stop(self):
        text = "x" + " " * 160 + "y\n</think>\n\n```verilog\n" + (" " * 320 + "\n") * 2 + "module x(); endmodule\n```"
        self.server.answer = lambda number, body: completion(body, text=text)
        status, summary = self.run_it()
        self.assertEqual(status, 0)
        self.assertEqual(summary["accepted"], 3)


@unittest.skipUnless(os.environ.get("NEBIUS_LIGHTNING_TOKENIZER"), "set NEBIUS_LIGHTNING_TOKENIZER to the pinned file")
class RealTokenizer(unittest.TestCase):
    STEP_F = Path(os.environ.get("NEBIUS_LIGHTNING_STEP_F",
                                 Path(nl.VERILOG) / "data/train/base-think-full600/base_think_full600.jsonl"))

    def test_the_local_render_is_vllms_prompt_and_step_f_turns_rebuild(self):
        if not self.STEP_F.exists():
            self.skipTest(f"no step F file at {self.STEP_F} (set NEBIUS_LIGHTNING_STEP_F)")
        tok = nl.LightningTokenizer(Path(os.environ["NEBIUS_LIGHTNING_TOKENIZER"]))
        os.chdir(nl.VERILOG)
        checked = 0
        with self.STEP_F.open() as f:
            for line in f:
                r = json.loads(line)
                text = nl.prompt_text(nl.task_messages(r["task_dir"]), tok)
                self.assertEqual(tok.encode(text), r["prompt_token_ids"], r["completion_id"])
                usage = {k: r["usage"][k] for k in ("prompt_tokens", "completion_tokens")}
                v = nl.rebuild(r["emitted_text"], r["finish_reason"], usage, r["prompt_token_ids"], text,
                               {"token_ids": r["completion_token_ids"]}, tok)
                if v["status"] == "exact":
                    self.assertEqual(v["canonical"], r["emitted_canonical"])
                checked += 1
                if checked == 200:
                    break


if __name__ == "__main__":
    unittest.main()
