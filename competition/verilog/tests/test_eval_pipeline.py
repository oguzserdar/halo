#!/usr/bin/env python3
"""End-to-end dry run of the sampling and eval scripts against a local stub of an OpenAI-compatible server.

The stub answers every request with a constant-output design for the module the prompt names (or, for one task, a
copy of a deliberately broken answer), so the expected counts are known: no sample passes, the constant designs
compile. This proves the request format, the settings sidecar, the scoring path and the counting, not any model. The
same path runs on a small generated eval set (generate.py output), as it runs on freshly generated items.
"""

import contextlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build_offline_grpo  # noqa: E402
import isolation  # noqa: E402
from eval import eval_pass1, frozen, paid_requests, run_eval, sample_completions  # noqa: E402
from eval.answers import request_seed  # noqa: E402
from prompts import PROMPT_VERSION  # noqa: E402
from tasksets import load_taskset  # noqa: E402

STUB = ["--model", "stub", "--model-revision", "stub@0", "--used-for", "debug", "--max-requests", "1000"]
HELDOUT = ["--tasks", "hand-heldout"]
DEBUG = ["--used-for", "debug"]
LOG_DIR = tempfile.TemporaryDirectory()


def setUpModule():
    os.environ["HALO_RUNS_LOG"] = str(Path(LOG_DIR.name) / "RUNS.jsonl")  # subprocesses inherit it


def tearDownModule():
    LOG_DIR.cleanup()


# module name -> meta.json, for every task the stub may be asked about (generated sets add theirs)
MODULES = {d.name: json.loads((d / "meta.json").read_text()) for d in (ROOT / "tasks").iterdir()
           if (d / "meta.json").exists()}


DEV_DIGEST = "d" * 64  # the registered dev set as the frozen-file check sees it here (see EvalPipeline.setUp)


def committed_frozen(folder: Path, n: int) -> Path:
    """A frozen settings file matching the stub runs, committed in its own git repository under folder."""
    repo = folder / "frozen-repo"
    repo.mkdir()
    path = repo / "FROZEN_SETTINGS.json"
    path.write_text(json.dumps({
        "frozen": True, "prompt_version": PROMPT_VERSION, "n": n, "max_tokens": 16384, "thinking": "off",
        "chat_template_kwargs": {"enable_thinking": False}, "temperature": 0.8, "top_p": 0.95, "top_k": -1,
        "min_p": 0.0, "repetition_penalty": 1.0, "dev_taskset_digest": DEV_DIGEST}))
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "add", path.name], check=True)
    subprocess.run([*git, "commit", "-qm", "freeze"], check=True)
    return path


class Stub(BaseHTTPRequestHandler):
    TOKEN_IDS = True  # answer return_token_ids as vLLM does

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.path == "/v1/chat/completions"
        self.server.append((body["model"], body["seed"]))
        module = re.search(r"module named `(\w+)`", body["messages"][0]["content"]).group(1)
        if module == "gray_encode6":
            text = "```verilog\nmodule gray_encode6(input [5:0] bin, output [5:0] gray)\nendmodule\n```"
        else:
            meta = MODULES[module]
            ports = (["input clk"] if meta["kind"] == "seq" else []) + \
                [f"input [{p['width'] - 1}:0] {p['name']}" for p in meta["inputs"]] + \
                [f"output [{p['width'] - 1}:0] {p['name']}" for p in meta["outputs"]]
            assigns = "".join(f"  assign {p['name']} = 0;\n" for p in meta["outputs"])
            text = f"```verilog\nmodule {module}({', '.join(ports)});\n{assigns}endmodule\n```"
        assert body["chat_template_kwargs"] == {"enable_thinking": False}
        assert (body["top_k"], body["min_p"], body["repetition_penalty"]) == (-1, 0.0, 1.0)
        reply = {"choices": [{"message": {"role": "assistant", "content": text, "reasoning_content": None},
                              "finish_reason": "stop"}],
                 "usage": {"completion_tokens": 50}}
        if body.get("return_token_ids") and Stub.TOKEN_IDS:
            reply["prompt_token_ids"] = [1, 2, 3]
            reply["choices"][0]["token_ids"] = [4, 5]
        out = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class EvalPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.items = Path(tmp.name) / "fresh-101"
        subprocess.run([sys.executable, "generate.py", "--split", "eval", "--seed", "101", "--exclude-manifest",
                        "items/eval-seed5/manifest.jsonl",
                        "--n", "6", "--workers", "2", "--out", str(cls.items)], cwd=ROOT, check=True,
                       capture_output=True)
        cls.generated = load_taskset(str(cls.items))
        MODULES.update({t.module: json.loads((t.dir / "meta.json").read_text()) for t in cls.generated.tasks})

    def setUp(self):
        self.requests = []
        self.url = "http://127.0.0.1:8000"

        # Exercise urllib and the HTTP handler over connected sockets without binding a listening port.
        def connect(connection):
            address = connection.host, connection.port
            self.assertEqual(address, ("127.0.0.1", 8000))
            client, peer = socket.socketpair()

            def respond():
                with peer:
                    Stub(peer, address, self.requests)

            threading.Thread(target=respond, daemon=True).start()
            connection.sock = client

        # The generated sets here have no isolation report; the gate itself is tested in test_sampler_resume.py.
        for mock in (patch("http.client.HTTPConnection.connect", connect), patch.dict(os.environ, {"no_proxy": "*"}),
                     patch.object(isolation, "verify_report", create=True),
                     patch.object(frozen, "registered_dev_set", lambda registry: SimpleNamespace(
                         name="dev", digest=DEV_DIGEST)),
                     patch.object(run_eval, "ANSWERS_DIR", Path(LOG_DIR.name) / f"answers-{self.id()}")):
            mock.start()
            self.addCleanup(mock.stop)

    def test_fresh_eval_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "answers.jsonl"
            stdout = io.StringIO()
            command = ["--base-url", self.url, *STUB, *HELDOUT, "--seed", "81", "--n", "2", "--out", str(out)]
            with contextlib.redirect_stdout(stdout), patch.object(sys, "argv", ["run_eval.py", *command]):
                status = run_eval.main(command)
            self.assertEqual(status, 0)
            heldout = load_taskset("hand-heldout")
            logged = json.loads(Path(os.environ["HALO_RUNS_LOG"]).read_text().splitlines()[-1])
            self.assertEqual((logged["used_for"], logged["model"], logged["model_revision"], logged["seeds"]),
                             ("debug", "stub", "stub@0", [81]))
            self.assertEqual((logged["task_set_digest"], logged["output"]), (heldout.digest, str(out)))
            self.assertIn("run_eval.py --base-url", logged["command"])
            self.assertIn("--seed 81 --n 2", logged["command"])
            self.assertEqual((logged["headline"]["pass"], logged["headline"]["expected"]), (0, 14))
            self.assertEqual((logged["max_tokens"], logged["headline"]["truncation_pct"]), (16384, 0.0))
            self.assertIn("overall                      0/14 = 0.00%", stdout.getvalue())
            self.assertNotIn("TRUNCATION >=", stdout.getvalue())
            self.assertCountEqual(self.requests,
                                  [("stub", request_seed(81, t, i)) for t in heldout.ids for i in range(2)])
            # 7 held-out tasks x 2 = 14 samples; gray_encode6's 2 fail to compile, the other 12 compile; none pass.
            self.assertIn("pass@1 0/14", stdout.getvalue())
            self.assertIn("compiled 12/14", stdout.getvalue())
            self.assertIn("simulated 12/14", stdout.getvalue())
            settings = json.loads(Path(str(out) + ".settings.json").read_text())
            self.assertEqual((settings["taskset"], settings["role"], settings["seed"]),
                             ("hand-heldout", "hand-heldout", 81))
            self.assertEqual(settings["taskset_digest"], heldout.digest)
            records = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertCountEqual([(r["task"], r["sample_index"]) for r in records],
                                  [(t, i) for t in settings["tasks"] for i in range(2)])
            self.assertEqual((settings["thinking"], settings["model_revision"], settings["token_ids"]),
                             ("off", "stub@0", True))
            for r in records:
                self.assertEqual((r["prompt_token_ids"], r["completion_token_ids"]), ([1, 2, 3], [4, 5]))
                self.assertEqual(r["request_seed"], request_seed(81, r["task"], r["sample_index"]))
                self.assertEqual(r["task_dir"], f"tasks/{r['task']}")

    def test_fresh_eval_command_on_generated_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "answers.jsonl"
            stdout = io.StringIO()
            # A role-eval set is official: it runs only against a committed, frozen settings file.
            with contextlib.redirect_stdout(stdout), patch.object(frozen, "FROZEN", committed_frozen(Path(tmp), 2)):
                status = run_eval.main(["--base-url", self.url, *STUB, "--seed", "7", "--n", "2",
                                        "--tasks", str(self.items), "--out", str(out)])
            self.assertEqual(status, 0)
            ids = self.generated.ids
            self.assertEqual(len(ids), 6)
            self.assertCountEqual(self.requests, [("stub", request_seed(7, t, i)) for t in ids for i in range(2)])
            # Constant designs compile and simulate on every item and pass none (each item's constant ceiling < 1).
            for line in ("pass@1 0/12", "compiled 12/12", "simulated 12/12", "missing 0"):
                self.assertIn(line, stdout.getvalue())
            for family in {t.family for t in self.generated.tasks}:
                self.assertIn(family, stdout.getvalue())
            settings = json.loads(Path(str(out) + ".settings.json").read_text())
            self.assertEqual((settings["role"], settings["tasks"]), ("eval", ids))
            self.assertEqual(settings["taskset_digest"], self.generated.digest)
            with self.assertRaisesRegex(SystemExit, "official eval refused"):  # scoring checks the same rule
                eval_pass1.main([*DEBUG, str(out)])
            records = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual({r["task_dir"] for r in records}, {str(t.dir) for t in self.generated.tasks})
            # An item edited after sampling makes the run unverifiable.
            spec = self.generated.tasks[0].dir / "spec.md"
            original = spec.read_text()
            spec.write_text(original + " Edited.")
            try:
                r = subprocess.run([sys.executable, str(ROOT / "eval/eval_pass1.py"), *DEBUG, str(out)],
                                   capture_output=True,
                                   text=True)
            finally:
                spec.write_text(original)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("spec.md", r.stderr)

    def test_missing_token_ids_stop_after_one_probe(self):
        with patch.object(Stub, "TOKEN_IDS", False), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(SystemExit, "probe request failed"):
                run_eval.main(["--base-url", self.url, *STUB, *HELDOUT, "--seed", "5", "--n", "1"])
        self.assertEqual(len(self.requests), 1)

    def test_completion_ids_from_logprob_entries(self):
        choice = {"logprobs": {"content": [{"token": "token_id:7"}, {"token": "token_id:8"}]}}
        self.assertEqual(sample_completions.token_ids({"prompt_token_ids": [1]}, choice), ([1], [7, 8]))
        with self.assertRaises(RuntimeError):
            sample_completions.token_ids({}, {"token_ids": [7]})

    def test_hub_model_needs_a_revision(self):
        with self.assertRaisesRegex(SystemExit, "model-revision is required"):
            sample_completions.main(["--base-url", self.url, "--model", "stub", "--split", "heldout", "--n", "1",
                                     "--max-requests", "7", "--out", "/nonexistent/x.jsonl"])
        self.assertEqual(self.requests, [])

    def test_official_set_refused_without_frozen_settings(self):
        # A role-eval set is official whatever its folder is called; the committed template is not frozen yet.
        for used_for in ("debug", "val", "official"):
            with self.subTest(used_for=used_for), self.assertRaisesRegex(SystemExit, "official eval refused"):
                run_eval.main(["--base-url", self.url, *STUB[:4], "--used-for", used_for, "--max-requests", "1000",
                               "--seed", "1", "--n", "1",
                               "--tasks", str(self.items)])
        self.assertEqual(self.requests, [])

    def test_fresh_eval_refuses_a_training_set_before_sampling(self):
        with self.assertRaisesRegex(SystemExit, "role hand-train"):
            run_eval.main(["--base-url", self.url, *STUB, "--seed", "1", "--n", "1",
                           "--tasks", "hand-train"])
        self.assertEqual(self.requests, [])

    def test_builder_refuses_held_out_family_items(self):
        item = self.generated.tasks[0]
        rec = {"task": item.id, "task_dir": str(item.dir), "spec_sha256": item.spec_sha256, "completion_id": "c",
               "source": "model:x", "message": {"role": "assistant", "content": "x"}, "finish_reason": "stop"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.jsonl"
            path.write_text(json.dumps(rec) + "\n")
            with self.assertRaisesRegex(SystemExit, "held out"):
                build_offline_grpo.build(path, False, tasks="hand-train")
            with self.assertRaisesRegex(SystemExit, "role eval"):
                build_offline_grpo.build(path, False, tasks=str(self.items))
            # A folder relabelled as training data still holds held-out families, so it does not load as one.
            relabelled = Path(tmp) / "relabelled"
            shutil.copytree(self.items, relabelled)
            lines = (relabelled / "manifest.jsonl").read_text().splitlines()
            header = {**json.loads(lines[0]), "split": "train"}
            (relabelled / "manifest.jsonl").write_text("\n".join([json.dumps(header)] + lines[1:]) + "\n")
            with self.assertRaisesRegex(SystemExit, "does not belong in a train set"):
                build_offline_grpo.build(path, False, tasks=str(relabelled))

    def test_fresh_eval_reports_missing_after_a_request_error(self):
        stdout = io.StringIO()
        real = paid_requests.post
        answered = []

        def first_only(*args):  # the probe gets its answer; every later request fails
            if answered:
                raise RuntimeError("offline")
            answered.append(1)
            return real(*args)

        with patch.object(paid_requests, "post", side_effect=first_only), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            status = run_eval.main(["--base-url", self.url, *STUB, *HELDOUT, "--seed", "5", "--n", "1"])
        self.assertNotEqual(status, 0)
        self.assertIn("pass@1 0/7", stdout.getvalue())  # 7 held-out tasks x 1; the probe's answer came back
        self.assertIn("missing 6", stdout.getvalue())

    def test_failed_probe_stops_the_run_after_one_request(self):
        with patch.object(paid_requests, "post", side_effect=RuntimeError("offline")) as sent, \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(SystemExit, "probe request failed"):
                run_eval.main(["--base-url", self.url, *STUB, *HELDOUT, "--seed", "5", "--n", "1"])
        self.assertEqual(sent.call_count, 1)

    def test_sampler_run_directly_refuses_a_role_eval_set_without_frozen_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(SystemExit, "official eval refused"):
                sample_completions.main(["--base-url", self.url, "--model", "stub", "--model-revision", "stub@0",
                                         "--tasks", str(self.items), "--n", "1", "--max-requests", "6",
                                         "--out", f"{tmp}/x.jsonl"])
            self.assertEqual(self.requests, [])
            self.assertFalse(Path(f"{tmp}/x.jsonl").exists())
            with patch.object(frozen, "FROZEN", committed_frozen(Path(tmp), 1)), \
                    contextlib.redirect_stdout(io.StringIO()):
                status = sample_completions.main(["--base-url", self.url, "--model", "stub", "--model-revision",
                                                  "stub@0", "--tasks", str(self.items), "--n", "1", "--seed", "99",
                                                  "--max-requests", "6", "--out", f"{tmp}/x.jsonl"])
            self.assertEqual((status, len(self.requests)), (0, len(self.generated.ids)))

    def test_local_checkpoint_server_lifetime(self):
        with patch("subprocess.Popen") as start, patch.object(run_eval, "wait_for_server") as ready, \
                patch("socket.socket") as sock:
            sock.return_value.__enter__.return_value.getsockname.return_value = ("127.0.0.1", 9999)
            with run_eval.serve("/tmp/checkpoint-16") as url:
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                command = start.call_args.args[0]
                self.assertEqual(command[:3], ["vllm", "serve", "/tmp/checkpoint-16"])
                self.assertEqual(command[command.index("--port") + 1], url.rsplit(":", 1)[1])
                ready.assert_called_once()
                start.return_value.terminate.assert_not_called()
            start.return_value.terminate.assert_called_once()
            start.return_value.wait.assert_called_once()

    def test_preflight_fails_before_sampling(self):
        for missing in ("iverilog", "vvp"):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                other = "vvp" if missing == "iverilog" else "iverilog"
                (Path(tmp) / other).symlink_to(sys.executable)
                r = subprocess.run([sys.executable, "-m", "eval.run_eval", *STUB, *HELDOUT, "--seed", "1"],
                                   cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PATH": tmp, "HALO_ICARUS": "path"})
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(missing, r.stderr)
                self.assertIn("PATH", r.stderr)

    def test_sample_then_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "base.jsonl"
            args = ["--base-url", self.url, "--model", "stub", "--model-revision", "stub@0", "--max-requests", "100"]
            self.assertEqual(sample_completions.main(args + ["--split", "heldout", "--n", "2", "--out", str(out),
                                                              "--concurrency", "4"]), 0)
            r = subprocess.run([sys.executable, str(ROOT / "eval/eval_pass1.py"), *DEBUG, str(out), str(out)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            print(r.stdout)
            # 7 held-out tasks x 2 = 14 samples; gray_encode6's 2 fail to compile, the other 12 compile; none pass.
            self.assertIn("pass@1 0/14", r.stdout)
            self.assertIn("compiled 12/14", r.stdout)
            self.assertIn("simulated 12/14", r.stdout)
            self.assertIn("repo_commit", r.stdout)
            # Calibration path: train split -> builder -> Halo row check. Constant answers tie in every group.
            cal = Path(tmp) / "cal.jsonl"
            self.assertEqual(sample_completions.main(args + ["--split", "train", "--n", "3", "--out", str(cal)]), 0)
            rows, man = Path(tmp) / "rows.jsonl", Path(tmp) / "man.json"
            build = [sys.executable, str(ROOT / "build_offline_grpo.py"), "--completions", str(cal),
                     "--out", str(rows), "--manifest", str(man), "--model-revision", "stub@0"]
            r = subprocess.run(build, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, "all-tied data must not produce a training file by default")
            r = subprocess.run(build + ["--keep-tied"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, "groups with no full pass are not written by default")
            r = subprocess.run(build + ["--keep-tied", "--partial-credit"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            summary = json.loads(man.read_text())["summary"]
            self.assertEqual((summary["groups"], summary["groups_mixed_rewards"], summary["rows_written"]),
                             (16, 0, 16))  # one tied group and one row per training task
            self.assertTrue(summary["provenance"]["iverilog"])
            self.assertEqual((summary["slots"]["requested_slots"], summary["slots"]["missing"]), (48, 0))
            self.assertEqual((summary["run"]["run_seed"], summary["run"]["model_revision"]), (1234, "stub@0"))
            # The SFT arm reads the same file through the same intake; constant answers never pass.
            sft = [sys.executable, str(ROOT / "build_sft_rows.py"), "--completions", str(cal), "--out",
                   str(Path(tmp) / "sft.jsonl"), "--manifest", str(Path(tmp) / "sft.json"), "--model-revision", "stub@0"]
            r = subprocess.run(sft, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("no completion passed", r.stderr)
            halo = Path(os.environ.get("HALO_CHECKOUT", "/nonexistent"))
            if halo.exists():  # set HALO_CHECKOUT to a Halo clone to include the renderer check
                r = subprocess.run([sys.executable, str(ROOT / "validate_halo_rows.py"), str(rows),
                                    "--halo-checkout", str(halo)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("16 rows passed, 0 failed; 0 groups with mixed rewards", r.stdout)


if __name__ == "__main__":
    unittest.main()
