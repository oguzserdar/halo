"""The Modal launchers refuse on this machine, before anything is created on Modal, when the isolation report does not
pass or a plan step fails its own gate; downloaded results are never overwritten. Modal is replaced by a fake module
that records any attempt to create a sandbox, app run or call. No Modal account is contacted.

    VERILOG_DIR=<competition/verilog checkout> python3 -m unittest test_launchers  (a copy of it gets a failing report)
"""

import contextlib
import datetime
import hashlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import budget_ledger  # noqa: E402
import eval_budget  # noqa: E402
import eval_pair  # noqa: E402
import ledger_hold  # noqa: E402
import make_f_plan  # noqa: E402
import make_eval_plan  # noqa: E402
import sft_quote  # noqa: E402
import bakeoff  # noqa: E402
import make_sft_plan  # noqa: E402
import paid_preflight  # noqa: E402
import sample_job  # noqa: E402

VERILOG = Path(os.environ.get("VERILOG_DIR", Path.home() / "Documents/halo-entry/halo-private/competition/verilog"))
FAKE_MODAL = '''
import os


def _rent(*args, **kwargs):
    with open(os.environ["MODAL_MARKER"], "a") as f:
        f.write("rented\\n")
    raise SystemExit("rented")


calls = []  # every image method called, in order
function_kwargs = {}


class _Chain:
    def __getattr__(self, name):
        def call(*args, **kwargs):
            calls.append(name)
            return self
        return call


class Image:
    from_registry = staticmethod(lambda *args, **kwargs: _Chain())


class Volume:
    from_name = staticmethod(lambda *args, **kwargs: _Chain())


class App:
    lookup = staticmethod(lambda *args, **kwargs: _Chain())  # names an app; the sandbox is what bills

    def __init__(self, *args, **kwargs):
        pass

    def function(self, *args, **kwargs):
        function_kwargs.update(kwargs)
        return lambda f: f

    run = _rent


sandbox_kwargs = {}


def _create(*args, **kwargs):
    sandbox_kwargs.update(kwargs)
    _rent()


class Sandbox:
    create = staticmethod(_create)
    list = staticmethod(lambda *args, **kwargs: iter(()))


class exception:
    class Error(Exception):
        pass

    class ResourceExhaustedError(Error):
        pass


enable_output = _rent
'''


def failing_checkout(tmp: Path) -> Path:
    """A copy of the checkout whose isolation report fails, whatever the real report says."""
    copy = tmp / "verilog"
    shutil.copytree(VERILOG, copy, ignore=shutil.ignore_patterns("__pycache__", "*.lock"))
    (copy / "data" / "isolation-report.json").write_text(json.dumps({"verdict": {"active": "fail"}}))
    return copy


def git_repo(path: Path) -> Path:
    """A git checkout with one commit, standing in for the checkout an export is made from."""
    (path / "eval").mkdir(parents=True)
    (path / "eval" / "FROZEN_SETTINGS.json").write_text("{}")
    git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run([*git, "add", "eval"], check=True)
    subprocess.run([*git, "commit", "-qm", "c"], check=True)
    return path


def spawner(spawn):
    """A stand-in for modal_G.train: with_options(timeout=...) returns itself, spawn is ``spawn``."""
    mock = unittest.mock.Mock(spawn=spawn)
    mock.with_options.return_value = mock
    return mock


def new_ledger(path: Path, total="15", reservations=()) -> Path:
    path.write_text(json.dumps({"total_usd": total, "reservations": list(reservations)}))
    return path


class Launchers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.checkout = failing_checkout(Path(tmp.name))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        (self.tmp / "fake").mkdir()
        (self.tmp / "fake" / "modal.py").write_text(FAKE_MODAL)
        self.marker = self.tmp / "rented"
        # a vllm on PATH that only records that it was started
        (self.tmp / "bin").mkdir()
        vllm = self.tmp / "bin" / "vllm"
        vllm.write_text(f"#!/bin/sh\necho started >> {self.marker}\n")
        vllm.chmod(0o755)
        self.repo, self.ledger = git_repo(self.tmp / "e-repo"), new_ledger(self.tmp / "budget.json")

    def launch(self, script: str, *args, **env) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HERE / script), *map(str, args)], cwd=HERE, capture_output=True,
                              text=True, env={**os.environ, "PYTHONPATH": str(self.tmp / "fake"),
                                              "MODAL_MARKER": str(self.marker), "E_REPO": str(self.repo),
                                              "HALO_BUDGET_LEDGER": str(self.ledger), **env})

    def assert_refused_before_renting(self, run: subprocess.CompletedProcess):
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("refused before anything was rented", run.stdout + run.stderr)
        self.assertFalse(self.marker.exists(), "something was created on Modal")

    def plan(self, steps) -> Path:
        plan = self.tmp / "plan.json"
        plan.write_text(json.dumps(steps))
        return plan

    def human_step(self, revision=sample_job.REVISION):
        return ["human", "sample", ["--model-revision", revision, "--tasks", "hand-heldout", "--n", "1",
                                    "--max-requests", "7", "--out", "{out}/h.jsonl"]]

    def test_modal_sample_refuses_without_a_passing_isolation_report(self):
        run = self.launch("modal_sample.py", self.plan([self.human_step()]), 5, E_SRC=str(self.checkout))
        self.assert_refused_before_renting(run)

    def test_modal_sample_refuses_an_empty_plan_or_another_revision(self):
        for steps, pattern in (([], "no step"), ([self.human_step("other")], "this job serves")):
            with self.subTest(pattern=pattern):
                run = self.launch("modal_sample.py", self.plan(steps), 5, E_SRC=str(self.checkout))
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(pattern, run.stderr)
                self.assertFalse(self.marker.exists())

    def test_the_sampling_cap_is_finite_positive_and_within_the_owner_cap(self):
        for cap in ("nan", "inf", "0", "-2", "15.01"):
            with self.subTest(cap=cap):
                run = self.launch("modal_sample.py", self.plan([self.human_step()]), cap, E_SRC=str(self.checkout))
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("the cap must be", run.stderr)
                self.assertFalse(self.marker.exists())

    def test_modal_e_refuses_without_a_passing_isolation_report(self):
        run = self.launch("modal_E.py", 5, E_SRC=str(self.checkout))
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(self.marker.exists(), "something was created on Modal")

    def test_the_sampling_worker_refuses_before_starting_vllm(self):
        out = self.tmp / "out"
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}"}
        serve, steps = sample_job.load_plan(str(self.plan([self.human_step()])))
        with unittest.mock.patch.dict(os.environ, env), contextlib.chdir(self.checkout), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sample_job.run_job(out, serve, steps, time.time() + 60, 2048), 1)
            self.assertEqual(sample_job.run_job(out, serve, [], time.time() + 60, 2048), 1)
        self.assertIn("refused before vLLM started", json.loads((out / "report.json").read_text())["stopped"])
        self.assertFalse(self.marker.exists(), "vLLM was started")

    def test_the_sampling_job_counts_from_the_launch_deadline(self):
        out = self.tmp / "out"
        serve, steps = sample_job.load_plan(str(self.plan([self.human_step()])))
        with unittest.mock.patch.object(sample_job, "verify_isolation",
                                        side_effect=AssertionError("checks ran after the deadline")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sample_job.run_job(out, serve, steps, time.time() - 1, 2048), 1)
        self.assertIn("budget ran out", json.loads((out / "report.json").read_text())["stopped"])
        self.assertFalse(self.marker.exists())

    def test_the_export_carries_an_attestation_of_the_committed_files(self):
        repo = self.tmp / "repo"
        (repo / "eval").mkdir(parents=True)
        (repo / "eval" / "FROZEN_SETTINGS.json").write_text('{"frozen": true}')
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run([*git, "add", "eval"], check=True)
        subprocess.run([*git, "commit", "-qm", "c"], check=True)
        export = self.tmp / "export"
        shutil.copytree(repo, export, ignore=shutil.ignore_patterns(".git"))
        files = paid_preflight.attest_committed(repo, export)["files"]
        self.assertEqual(list(files), ["eval/FROZEN_SETTINGS.json"])
        self.assertEqual(json.loads((export / ".committed.json").read_text())["files"], files)
        (export / "eval" / "FROZEN_SETTINGS.json").write_text('{"frozen": false}')
        self.assertEqual(paid_preflight.attest_committed(repo, export)["files"], {}, "a changed copy is not attested")
        (repo / "eval" / "FROZEN_SETTINGS.json").write_text('{"frozen": false}')
        self.assertEqual(paid_preflight.attest_committed(repo, export)["files"], {}, "an uncommitted change is not")

    def test_a_plan_step_that_fails_its_gate_is_refused(self):
        steps = [("human", [sys.executable, "eval/sample_completions.py", "--base-url", "http://x", "--model", "m",
                            "--model-revision", "r", "--tasks", "hand-heldout", "--n", "1", "--out", "{out}/h.jsonl"])]
        with self.assertRaisesRegex(SystemExit, "step human.*--max-requests is required"):
            paid_preflight.verify_steps(VERILOG, steps)

    def test_downloaded_results_are_never_overwritten(self):
        dest = self.tmp / "results" / "20261205-000000"
        paid_preflight.verify_new_destination(dest)
        dest.mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, "not overwritten"):
            paid_preflight.verify_new_destination(dest)


GATE = ["render-gate", "true competition/verilog/check_render_tokens.py"]  # a gate that passes, for the runs here


def g_plan(*steps, deliver=("out/adapter",), gate=GATE) -> dict:
    return {"steps": [gate, *map(list, steps)], "deliver": list(deliver), "gpus": 2}


def sft_export(root: Path) -> Path:
    """An export holding the rows, the manifest and one teacher source, as make_sft_plan.py reads them."""
    data = root / "competition" / "verilog" / "data"
    (data / "train").mkdir(parents=True)
    (data / "teacher").mkdir()
    (data / "teacher" / "kimi.jsonl").write_text("{}\n")
    (data / "train" / "lightning_sft.jsonl").write_text("{}\n")
    (data / "train" / "sft_manifest.json").write_text(json.dumps({"summary": {
        "sources": [{"run": {"completions_file": "data/teacher/kimi.jsonl"}}],
        "train_overrides": {"2_passes": "--max_steps=12 --save_steps=2 --output_dir={run}/sft",
                            "3_passes": "--max_steps=18 --save_steps=3 --output_dir={run}/sft"}}}))
    return root


class TrainingLauncher(unittest.TestCase):
    """modal_G: plan, cap, clock and run-directory rules, on this machine and in the GPU function."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.checkout = failing_checkout(Path(tmp.name))
        cls.fake = sys.modules["modal"] = fake_modal(Path(tmp.name))
        sys.modules.pop("modal_G", None)
        with unittest.mock.patch.dict(os.environ, {"G_SRC": tmp.name, "G_GPUS": "2"}):
            cls.g = importlib.import_module("modal_G")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.marker = self.tmp / "rented"
        for mock in (unittest.mock.patch.object(self.g, "RUNS", self.tmp / "runs"),
                     unittest.mock.patch.object(self.g, "HALO", self.tmp),
                     unittest.mock.patch.object(self.g, "verify_isolation", lambda checkout, timeout=None: None),
                     contextlib.redirect_stdout(io.StringIO())):
            mock.start() if hasattr(mock, "start") else mock.__enter__()
            self.addCleanup(mock.stop if hasattr(mock, "stop") else lambda m=mock: m.__exit__(None, None, None))

    def launch(self, plan, cap, **env) -> subprocess.CompletedProcess:
        (self.tmp / "fake").mkdir(exist_ok=True)
        (self.tmp / "fake" / "modal.py").write_text(FAKE_MODAL)
        path = self.tmp / "plan.json"
        path.write_text(json.dumps(plan))
        export = self.export
        return subprocess.run([sys.executable, str(HERE / "modal_G.py"), str(path), str(cap)], cwd=HERE,
                              capture_output=True, text=True,
                              env={**os.environ, "PYTHONPATH": str(self.tmp / "fake"), "MODAL_MARKER": str(self.marker),
                                   "G_SRC": str(export), **env})

    @property
    def export(self) -> Path:
        """An export whose manifest the gate is built from, with the failing checkout's isolation report."""
        export = self.tmp / "export"
        if not export.exists():
            sft_export(export)
            verilog = export / "competition" / "verilog"
            for name in os.listdir(self.checkout):
                if name != "data":
                    (verilog / name).symlink_to(self.checkout / name)
            for name in os.listdir(self.checkout / "data"):
                if not (verilog / "data" / name).exists():  # the export's own rows and manifest stay
                    (verilog / "data" / name).symlink_to(self.checkout / "data" / name)
        return export

    def gated(self, *steps, **kwargs) -> dict:
        return g_plan(*steps, gate=["render-gate", make_sft_plan.gate_command(self.export)], **kwargs)

    def refused(self, run, pattern):
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(pattern, run.stdout + run.stderr)
        self.assertFalse(self.marker.exists(), "something was created on Modal")

    def test_a_plan_must_open_with_the_render_gate(self):
        for plan, pattern in (([["train", "true"]], "the plan must be"),
                              ({**g_plan(["a", "true"]), "gpus": 8}, "the plan is for 8 GPUs"),
                              (g_plan(["a", "true"]), "not the render gate make_sft_plan.py writes"),
                              ({"steps": [["train", "true"]], "deliver": ["out"], "gpus": 2}, "render gate"),
                              (g_plan(["a", "true"], ["a", "true"]), "distinct"),
                              (g_plan(["a", "true"], deliver=()), "deliver"),
                              (g_plan(["a", "true"], deliver=("../x",)), "deliver")):
            with self.subTest(pattern=pattern):
                self.refused(self.launch(plan, 5, G_GPUS="2"), pattern)

    def test_the_gpu_count_and_the_cap_are_explicit_and_bounded(self):
        self.refused(self.launch(self.gated(["a", "true"]), 5), "the plan is for 2 GPUs")
        for cap in ("nan", "inf", "0", "-1", "15.01"):
            with self.subTest(cap=cap):
                self.refused(self.launch(self.gated(["a", "true"]), cap, G_GPUS="2"), "the cap must be")

    def test_the_isolation_report_is_checked_before_renting(self):
        self.refused(self.launch(self.gated(["a", "true"]), 5, G_GPUS="2"), "refused before anything was rented")

    def test_the_image_sets_its_environment_before_mounting_local_files(self):
        built = [c for c in self.fake.calls if c in ("env", "add_local_dir", "add_local_python_source")]
        self.assertEqual(built[:3], ["env", "add_local_dir", "add_local_python_source"])

    def test_cpu_and_memory_are_capped_at_the_priced_values(self):
        kwargs = self.fake.function_kwargs
        self.assertEqual(kwargs["cpu"], (self.g.CPUS, self.g.CPUS))
        self.assertEqual(kwargs["memory"], (self.g.MEMORY_GIB * 1024,) * 2)
        self.assertEqual((self.g.CPUS, self.g.MEMORY_GIB), (8.0, 128))

    def test_delivered_folders_keep_their_tree_under_an_existing_folder(self):
        cli = self.tmp / "modal"
        cli.write_text("#!/bin/sh\n[ -d \"$5\" ] || exit 3\necho \"$4 -> $5\" >> " + str(self.tmp / "got") + "\n")
        cli.chmod(0o755)
        dest = self.tmp / "G-results" / "s1"
        with unittest.mock.patch.object(paid_preflight, "MODAL_CLI", cli):
            self.g.download("runs/s1/report.json", dest)
            self.g.download("runs/s1/sft/checkpoint-12/resume_adapter", dest / "sft" / "checkpoint-12")
        self.assertEqual((self.tmp / "got").read_text().splitlines(),
                         [f"runs/s1/report.json -> {dest}",
                          f"runs/s1/sft/checkpoint-12/resume_adapter -> {dest / 'sft' / 'checkpoint-12'}"])

    def test_the_published_h200_price(self):
        # 2 x H200 at $0.001386/s, 8 cores and 128 GiB at the published rates: $15 buys 79.1 minutes.
        self.assertAlmostEqual(15 / self.g.DOLLARS_PER_SECOND / 60, 79.1, places=1)

    def test_the_gpu_function_checks_the_mounted_checkout_within_the_deadline(self):
        seen = []
        with unittest.mock.patch.object(self.g, "verify_isolation",
                                        lambda checkout, timeout=None: seen.append(timeout)):
            self.g.train(g_plan(), "s0", time.time() + 30)
        self.assertTrue(seen and 0 < seen[0] <= 30)
        with unittest.mock.patch.object(self.g, "CHECKOUT", self.checkout), \
                unittest.mock.patch.object(self.g, "verify_isolation", paid_preflight.verify_isolation), \
                self.assertRaisesRegex(SystemExit, "refused"):
            self.g.train(g_plan(["a", f"touch {self.marker}"]), "s1", time.time() + 60)
        self.assertFalse(self.marker.exists(), "a step ran")

    def test_one_clock_for_the_whole_job(self):
        first, second = self.tmp / "first", self.tmp / "second"
        done = self.g.train(g_plan(["one", f"sleep 0.7; touch {first}"], ["two", f"sleep 0.7; touch {second}"]),
                            "s1", time.time() + 1.4)
        self.assertTrue(first.exists())
        self.assertFalse(second.exists(), "the second step was given a fresh clock")
        self.assertEqual(done[-1]["exit"], "budget reached")
        self.assertEqual(self.g.train(g_plan(), "s2", time.time() - 1)[0]["exit"],
                         "budget reached before the job started")

    def test_a_failure_inside_a_pipeline_fails_the_step(self):
        done = self.g.train(g_plan(["piped", "false | tee /dev/null"], ["after", f"touch {self.marker}"]), "s1",
                            time.time() + 30)
        self.assertNotEqual(done[-1]["exit"], 0)
        self.assertEqual(done[-1]["step"], "piped")
        self.assertFalse(self.marker.exists())

    def test_a_stamp_is_never_reused(self):
        self.g.train(g_plan(), "s1", time.time() + 30)
        log = self.tmp / "runs" / "s1" / "render-gate.log"
        before = log.read_bytes()
        with self.assertRaisesRegex(SystemExit, "never reused"):
            self.g.train(g_plan(), "s1", time.time() + 30)
        self.assertEqual(log.read_bytes(), before)


class SftPlan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.export = Path(tmp.name) / "export"
        data = self.export / "competition" / "verilog" / "data"
        (data / "train").mkdir(parents=True)
        (data / "teacher").mkdir()
        (data / "teacher" / "kimi.jsonl").write_text("{}\n")
        (data / "train" / "lightning_sft.jsonl").write_text("{}\n")
        self.manifest = data / "train" / "sft_manifest.json"
        self.write_manifest("data/teacher/kimi.jsonl")

    def write_manifest(self, completions_file):
        self.manifest.write_text(json.dumps({"summary": {
            "sources": [{"run": {"completions_file": completions_file}}],
            "train_overrides": {"2_passes": "--max_steps=12 --save_steps=2 --output_dir={run}/sft",
                                "3_passes": "--max_steps=18 --save_steps=3 --output_dir={run}/sft"}}}))

    def test_the_plan_opens_with_the_gate_and_trains_with_the_manifest_overrides(self):
        plan = make_sft_plan.build_plan(self.export, 2)
        steps, deliver = modal_g_verify(plan)
        gate, train = steps[0][1], steps[1][1]
        self.assertIn("--completions competition/verilog/data/teacher/kimi.jsonl", gate)
        self.assertIn("--sft-manifest competition/verilog/data/train/sft_manifest.json", gate)
        self.assertIn("--max_steps=12 --save_steps=2 --output_dir={run}/sft", train)
        self.assertIn("--nproc_per_node=2", train)
        self.assertEqual(deliver, ["sft/checkpoint-12/resume_adapter"])
        self.assertNotIn("merge_expert_lora_on_save", train, "the YAML holds the fold, the plan adds nothing")

    V2_CONFIG = ("dataset:\n- competition/verilog/data/train/lightning_sft_thinking_v2.jsonl   # rows\n"
                 "lora_r: 64\npacking: true\nnum_train_epochs: 3\nsave_strategy: epoch\nsave_total_limit: 3\n"
                 "output_dir: /vol/runs/x\n")

    def v2_export(self, config=V2_CONFIG):
        data = self.export / "competition" / "verilog" / "data"
        (data / "train" / "lightning_sft_thinking_v2.jsonl").write_text(
            json.dumps({"prompt": [{"role": "user", "content": "x" * 3000}]}) + "\n")
        (data / "train" / "sft_thinking_v2_manifest.json").write_text(json.dumps({"summary": {
            "sources": [{"run": {"completions_file": "data/teacher/kimi.jsonl"}}],
            "train_overrides": {"3_passes": "--max_steps=126 --save_steps=126 --output_dir={run}/sft"}}}))
        configs = self.export / "competition" / "verilog" / "configs"
        configs.mkdir(exist_ok=True)
        (configs / "sft-lightning-verilog-lora-v2.yaml").write_text(config)

    # Lead, 5 Dec: SFT v2 trains r2-safety's thinking rows with the v2 config's own epochs (packed, so the steps are
    # known only in the run) and delivers every epoch checkpoint the run writes.
    def test_the_v2_plan_gates_with_its_config_trains_its_epochs_and_delivers_every_checkpoint(self):
        self.v2_export()
        plan = make_sft_plan.build_plan(self.export, None, v2=True)
        steps, deliver = modal_g_verify(plan)
        gate, train = steps[0][1].format(run="/vol/runs/R"), steps[1][1].format(run="/vol/runs/R")
        for part in ("--sft-config competition/verilog/configs/sft-lightning-verilog-lora-v2.yaml",
                     """--chat-template-kwargs '{"enable_thinking": true}'""",
                     "--sft-rows competition/verilog/data/train/lightning_sft_thinking_v2.jsonl",
                     "--sft-manifest competition/verilog/data/train/sft_thinking_v2_manifest.json",
                     "--completions competition/verilog/data/teacher/kimi.jsonl"):
            self.assertIn(part, gate)
        self.assertTrue(train.endswith("scripts/training/sft.py competition/verilog/configs/"
                                       "sft-lightning-verilog-lora-v2.yaml --output_dir=/vol/runs/R/sft"), train)
        self.assertNotIn("max_steps", train, "the config's epochs decide the steps, not the unpacked overrides")
        self.assertEqual(deliver, ["sft/checkpoint-*/resume_adapter"])
        self.assertEqual((plan["epochs"], plan["download"]), (3, "final"), "owner: download only the final adapter")
        for bad in ("first", "checkpoint-47", 3):  # TrainingMain stubs verify_plan, so the real one is checked here
            with self.subTest(bad=bad), self.assertRaisesRegex(SystemExit, "download"):
                modal_g_verify({**plan, "download": bad})

    # Owner, 5 Dec ~13:00 UTC: SFT v2 may take up to $25, once (astra-sft2): the approval is bound to the plan's
    # training command, its rows and its final quote, and the launch cap is that quote.
    def test_the_v2_approval_is_bound_to_the_command_rows_and_quote(self):
        self.v2_export()
        plan = make_sft_plan.build_plan(self.export, None, v2=True)
        approval = plan["approved_cap"]
        rows = self.export / make_sft_plan.V2["rows"]
        _, long_usd = sft_quote.estimate(sft_quote.row_chars(rows), 3, sft_quote.LONG_ROW_MARGIN)
        self.assertEqual((approval["source"], approval["limit_usd"], approval["cap_usd"], approval["train"]),
                         (make_sft_plan.V2_SOURCE, "25", str(long_usd), plan["steps"][1][1]))
        self.assertEqual(approval["rows_sha256"], hashlib.sha256(rows.read_bytes()).hexdigest())
        self.assertEqual((plan["memory_guard"], plan["epochs"]), ({"step": "sft-ep2-lora", "fraction": 0.9}, 3))
        g = modal_g_module()
        g.verify_plan(plan)
        off = make_sft_plan.build_plan(self.export, None, v2=True, packing=False)
        self.assertEqual(off["steps"][1][1], plan["steps"][1][1].replace(" --output_dir=", " --packing=false --output_dir="))
        self.assertEqual(off["approved_cap"]["train"], off["steps"][1][1], "each variant's approval names its command")
        cap = float(approval["cap_usd"])
        with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
            self.assertEqual(g.verify_budget(cap, plan, self.export), Decimal(approval["cap_usd"]))
            swapped = json.loads(json.dumps(plan))
            swapped["steps"][1][1] = off["steps"][1][1]
            grown = self.export / "grown"
            shutil.copytree(self.export, grown)
            (grown / make_sft_plan.V2["rows"]).write_text(
                (self.export / make_sft_plan.V2["rows"]).read_text() * 2)
            for budget, candidate, export, pattern in (
                    (cap + 0.01, plan, self.export, "quote"),
                    (cap, swapped, self.export, "training command"),
                    (cap, plan, grown, "rows"),
                    (cap, {**plan, "approved_cap": {**approval, "cap_usd": "25.01"}}, self.export, "quote"),
                    (16.0, {**plan, "approved_cap": None}, self.export, "at most")):
                with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, pattern):
                    g.verify_budget(budget, candidate, export)

    # Owner, 5 Dec ~13:45 UTC: a packing-off rerun may use up to another $20, once, only after the packed v2 run ended
    # with a memory-guard stop and is held or settled.
    def test_the_packing_off_fallback_has_its_own_bound_approval(self):
        self.v2_export()
        packed = make_sft_plan.build_plan(self.export, None, v2=True)
        off = make_sft_plan.build_plan(self.export, None, v2=True, packing=False)
        self.assertEqual((packed["approved_cap"]["source"], packed["approved_cap"]["limit_usd"]),
                         (make_sft_plan.V2_SOURCE, "25"))
        approval = off["approved_cap"]
        self.assertEqual((approval["source"], approval["limit_usd"], approval["train"]),
                         (make_sft_plan.V2_FALLBACK_SOURCE, "20", off["steps"][1][1]))
        g = modal_g_module()
        cap = float(approval["cap_usd"])
        with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
            self.assertEqual(g.verify_budget(cap, off, self.export), Decimal(approval["cap_usd"]))
            on_packed = json.loads(json.dumps(packed))
            on_packed["approved_cap"] = {**approval, "train": packed["steps"][1][1]}
            with self.assertRaisesRegex(SystemExit, "packing"):
                g.verify_budget(float(packed["approved_cap"]["cap_usd"]), on_packed, self.export)

    def test_the_fallback_needs_a_held_packed_run_stopped_by_the_memory_guard(self):
        g = modal_g_module()
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            ledger = new_ledger(here / "b.json", total="120")
            def report(run, exits):
                (here / "G-results" / run).mkdir(parents=True, exist_ok=True)
                (here / "G-results" / run / "report.json").write_text(json.dumps(
                    [{"step": f"s{i}", "exit": e} for i, e in enumerate(exits)]))
            with self.assertRaisesRegex(SystemExit, "no packed v2 run"):
                g.verify_fallback_allowed(ledger, here)
            budget_ledger.reserve_approved(ledger, "packed", "sft", Decimal("19.04"), make_sft_plan.V2_SOURCE,
                                           Decimal("25"))
            report("packed", [0, "memory guard: a GPU used 130000 of 143771 MiB"])
            with self.assertRaisesRegex(SystemExit, "held or settled"):
                g.verify_fallback_allowed(ledger, here)
            budget_ledger.hold(ledger, "packed", Decimal("6.10"))
            report("packed", [0, 0])
            with self.assertRaisesRegex(SystemExit, "memory guard"):
                g.verify_fallback_allowed(ledger, here)
            report("packed", [0, "memory guard: 3 GPU memory readings in a row failed"])
            g.verify_fallback_allowed(ledger, here)
            key = make_sft_plan.V2_FALLBACK_SOURCE
            budget_ledger.reserve_approved(ledger, "off", "sft", Decimal("19.04"), key, Decimal("20"), single=True)
            budget_ledger.settle(ledger, "off", Decimal("0.50"))
            with self.assertRaisesRegex(SystemExit, "once"):
                budget_ledger.reserve_approved(ledger, "off2", "sft", Decimal("1"), key, Decimal("20"), single=True)

    def test_the_v2_approval_is_spent_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = new_ledger(Path(tmp) / "b.json", total="120")
            key = make_sft_plan.V2_SOURCE
            budget_ledger.reserve_approved(path, "first", "sft", Decimal("16"), key, Decimal("25"))
            with self.assertRaisesRegex(SystemExit, "not settled"):
                budget_ledger.reserve_approved(path, "retry", "sft", Decimal("5"), key, Decimal("25"))
            budget_ledger.settle(path, "first", Decimal("12.50"))
            with self.assertRaisesRegex(SystemExit, "approval"):
                budget_ledger.reserve_approved(path, "retry", "sft", Decimal("13"), key, Decimal("25"))
            budget_ledger.reserve_approved(path, "retry", "sft", Decimal("12.50"), key, Decimal("25"))
            self.assertEqual([r.get("approval") for r in json.loads(path.read_text())["reservations"]], [key, key])

    def test_the_memory_guard_stops_on_an_overrun_or_blind_readings(self):
        g = modal_g_module()
        def run(readings, done=None, gpus=2):
            readings, killed = iter(readings), []
            done = iter(done) if done else None
            peak = g.watch_memory(lambda: next(readings), 0.9, lambda: killed.append(1),
                                  (lambda: next(done)) if done else (lambda: False), interval=0, gpus=gpus)
            return peak, killed
        peak, killed = run([[(50_000, 143_771), (40_000, 143_771)], [(120_000, 143_771), (131_000, 143_771)]])
        self.assertEqual((killed, peak["used_mib"], peak["stop"]), ([1], 131_000, "over"))
        peak, killed = run([[(50_000, 143_771)] * 2, [(60_000, 143_771)] * 2], done=[False, False, True])
        self.assertEqual((killed, peak["used_mib"], peak["stop"]), ([], 60_000, None))
        for blind in ([None, None, None], [[(1, 143_771)]] * 3, [None, [(1, 143_771)], None]):
            with self.subTest(blind=blind):
                peak, killed = run(blind)
                self.assertEqual((killed, peak["stop"]), ([1], "blind"))
        peak, killed = run([None, None, [(5, 143_771)] * 2, None, None, [(6, 143_771)] * 2], done=[False] * 6 + [True])
        self.assertEqual((killed, peak["stop"]), ([], None), "blind readings must be in a row")
        # astra-sft2b: a partial reading with a GPU over the fraction stops at once; a partial reading never resets
        peak, killed = run([[(140_000, 143_771)]])
        self.assertEqual((killed, peak["stop"], peak["used_mib"]), ([1], "over", 140_000))
        peak, killed = run([None, [(5, 143_771)], None])
        self.assertEqual((killed, peak["stop"]), ([1], "blind"), "a partial reading counts as blind")
        peak, killed = run([None, None, [(5, 143_771)], [(6, 143_771)]])
        self.assertEqual((killed, peak["stop"]), ([1], "blind"), "only a complete reading resets the count")

    def test_each_gpu_row_is_parsed_on_its_own(self):
        # astra-guard3: one GPU at 91% beside an "N/A" row used to discard both rows (a blind reading, no stop)
        g = modal_g_module()
        smi = unittest.mock.Mock(stdout="130000, 143771\nN/A, 143771\n")
        with unittest.mock.patch.object(g.subprocess, "run", lambda *a, **k: smi):
            reading = g.gpu_memory()
            killed = []
            peak = g.watch_memory(g.gpu_memory, 0.9, lambda: killed.append(1), lambda: False, interval=0, gpus=2)
        self.assertEqual(reading, [(130000, 143771)], "the parsable row is kept, the other leaves the reading short")
        self.assertEqual((killed, peak["stop"]), ([1], "over"))
        smi.stdout = "50000, 143771\nN/A, 143771\n"
        with unittest.mock.patch.object(g.subprocess, "run", lambda *a, **k: smi):
            killed = []
            peak = g.watch_memory(g.gpu_memory, 0.9, lambda: killed.append(1), lambda: False, interval=0, gpus=2)
        self.assertEqual((killed, peak["stop"]), ([1], "blind"), "an unparsable row keeps the reading blind")

    def test_the_guard_kills_the_whole_tree_including_new_sessions(self):
        g = modal_g_module()
        with tempfile.TemporaryDirectory() as tmp:
            pidfile = Path(tmp) / "child.pid"
            script = (f"import subprocess, sys, time\n"
                      f"c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)\n"
                      f"open({str(pidfile)!r}, 'w').write(str(c.pid))\n"
                      f"time.sleep(60)\n")
            proc = subprocess.Popen([sys.executable, "-c", script], start_new_session=True)
            for _ in range(100):
                if pidfile.exists() and pidfile.read_text():
                    break
                time.sleep(0.05)
            child = int(pidfile.read_text())
            known = g.descendants(proc.pid, set())
            self.assertIn(child, {pid for pid, _ in known})
            g.kill_tree(proc.pid, known)
            proc.wait(timeout=10)
            for _ in range(100):
                try:
                    os.kill(child, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.05)
            else:
                self.fail("the worker in its own session survived")

    V3_CONFIG = ("dataset:\n- competition/verilog/data/train/lightning_sft_thinking_v3.jsonl   # rows\n"
                 "lora_r: 64\nnum_train_epochs: 1\nsave_strategy: steps\nsave_steps: 0.5\nsave_total_limit: 2\n")

    def v3_export(self, config=V3_CONFIG, rows=383):
        data = self.export / "competition" / "verilog" / "data"
        (data / "train" / "lightning_sft_thinking_v3.jsonl").write_text(
            "".join(json.dumps({"prompt": [{"role": "user", "content": "x" * 20000}]}) + "\n" for _ in range(rows)))
        (data / "train" / "sft_thinking_v3_manifest.json").write_text(json.dumps({"summary": {
            "sources": [{"run": {"completions_file": "data/teacher/kimi.jsonl"}}]}}))
        configs = self.export / "competition" / "verilog" / "configs"
        configs.mkdir(exist_ok=True)
        (configs / "sft-lightning-verilog-lora-v3.yaml").write_text(config)

    # Owner, 5 Dec: SFT v3, base-only rows, 1 epoch, checkpoints at half and end; the cap is the quote within $15.
    def test_the_v3_plan_mirrors_v2_with_two_checkpoints_and_a_quoted_cap(self):
        self.v3_export()
        plan = make_sft_plan.build_plan(self.export, None, v3=True)
        g = modal_g_module()
        steps, deliver = g.verify_plan(plan)
        gate, train = steps[0][1].format(run="R"), steps[1][1].format(run="R")
        for part in ("--sft-config competition/verilog/configs/sft-lightning-verilog-lora-v3.yaml",
                     """--chat-template-kwargs '{"enable_thinking": true}'""",
                     "--sft-rows competition/verilog/data/train/lightning_sft_thinking_v3.jsonl",
                     "--sft-manifest competition/verilog/data/train/sft_thinking_v3_manifest.json"):
            self.assertIn(part, gate)
        self.assertTrue(train.endswith("sft-lightning-verilog-lora-v3.yaml --output_dir=R/sft"), train)
        self.assertEqual((deliver, plan["download"], plan["checkpoints"], plan["memory_guard"]),
                         (["sft/checkpoint-*/resume_adapter"], "final", 2, {"step": "sft-ep2-lora", "fraction": 0.9}))
        self.assertNotIn("approved_cap", plan)
        quote = plan["quoted_cap"]
        rows = self.export / make_sft_plan.V3["rows"]
        _, cap = sft_quote.estimate(sft_quote.row_chars(rows), 1, sft_quote.LONG_ROW_MARGIN)
        self.assertEqual((quote["cap_usd"], quote["epochs"], quote["train"]), (str(cap), 1, plan["steps"][1][1]))
        with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
            self.assertEqual(g.verify_budget(float(cap), plan, self.export), cap)
            for budget, candidate in ((float(cap) + 0.01, plan),
                                      (float(cap), {**plan, "quoted_cap": {**quote, "train": "other"}})):
                with self.assertRaises(SystemExit):
                    g.verify_budget(budget, candidate, self.export)
            g.verify_deliveries(["a", "b"], plan)
            with self.assertRaisesRegex(SystemExit, "2 epoch checkpoints"):
                g.verify_deliveries(["a", "b", "c"], plan)
        off = make_sft_plan.build_plan(self.export, None, packing=False, v3=True)
        self.assertEqual(off["steps"][1][1], plan["steps"][1][1].replace(".yaml ", ".yaml --packing=false "))
        self.assertEqual({k: v for k, v in off.items() if k not in ("steps", "quoted_cap")},
                         {k: v for k, v in plan.items() if k not in ("steps", "quoted_cap")})
        with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
            self.assertEqual(g.verify_budget(float(cap), off, self.export), cap)
            with self.assertRaises(SystemExit):  # the packed plan's cap record does not launch the packing-off command
                g.verify_budget(float(cap), {**off, "quoted_cap": quote}, self.export)
        self.v3_export(self.V3_CONFIG.replace("save_total_limit: 2", "save_total_limit: 1"))
        with self.assertRaisesRegex(SystemExit, "save_total_limit"):
            make_sft_plan.build_plan(self.export, None, v3=True)
        for bad in ("save_steps: 0.5", "num_train_epochs: 1"):
            self.v3_export(self.V3_CONFIG.replace(bad, bad.replace("0.5", "0.25").replace(": 1", ": 2")))
            with self.assertRaisesRegex(SystemExit, "half and end"):
                make_sft_plan.build_plan(self.export, None, v3=True)
        self.v3_export(rows=6000)  # far more rows than v3's: the quote passes the general $15
        with self.assertRaisesRegex(SystemExit, r"passes \$15"):
            make_sft_plan.build_plan(self.export, None, v3=True)

    def test_the_v4_plan_is_the_v3_recipe_on_the_v4_files(self):
        self.v3_export()  # v3's files exist too: the v4 plan must not pick them up
        configs = self.export / "competition" / "verilog" / "configs"
        train_dir = self.export / "competition" / "verilog" / "data" / "train"
        (train_dir / "lightning_sft_thinking_v4.jsonl").write_text(
            "".join(json.dumps({"prompt": [{"role": "user", "content": "y" * 25000}]}) + "\n" for _ in range(450)))
        (train_dir / "sft_thinking_v4_manifest.json").write_text(
            (train_dir / "sft_thinking_v3_manifest.json").read_text())
        (configs / "sft-lightning-verilog-lora-v4.yaml").write_text(self.V3_CONFIG.replace("_v3.jsonl", "_v4.jsonl"))
        v3 = make_sft_plan.build_plan(self.export, None, v3=True)
        g = modal_g_module()
        for packing in (True, False):
            plan = make_sft_plan.build_plan(self.export, None, packing=packing, v4=True)
            g.verify_plan(plan)
            gate, train = plan["steps"][0][1], plan["steps"][1][1]
            self.assertEqual(gate, make_sft_plan.gate_command(self.export, v4=True))
            for part in ("configs/sft-lightning-verilog-lora-v4.yaml", "lightning_sft_thinking_v4.jsonl",
                         "sft_thinking_v4_manifest.json"):
                self.assertIn(part, gate)
            self.assertNotIn("_v3", gate + train)
            self.assertEqual(train, v3["steps"][1][1].replace("-v3.yaml", "-v4.yaml").replace(
                ".yaml ", ".yaml --packing=false " if not packing else ".yaml "))
            self.assertEqual({k: v for k, v in plan.items() if k not in ("steps", "quoted_cap")},
                             {k: v for k, v in v3.items() if k not in ("steps", "quoted_cap")})
            rows = train_dir / "lightning_sft_thinking_v4.jsonl"
            cap = sft_quote.estimate(sft_quote.row_chars(rows), 1, sft_quote.LONG_ROW_MARGIN)[1]
            self.assertEqual((plan["quoted_cap"]["cap_usd"], plan["quoted_cap"]["train"]), (str(cap), train))
            self.assertNotEqual(plan["quoted_cap"]["rows_sha256"], v3["quoted_cap"]["rows_sha256"])
            with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
                self.assertEqual(g.verify_budget(float(cap), plan, self.export), cap)
                with self.assertRaises(SystemExit):  # v3's quote does not launch v4's rows
                    g.verify_budget(float(v3["quoted_cap"]["cap_usd"]), {**plan, "quoted_cap": v3["quoted_cap"]},
                                    self.export)
        with self.assertRaises(SystemExit):
            make_sft_plan.main(["--export", str(self.export), "--v3", "--v4", "--out", str(self.export / "x.json")])

    # Owner, 5 Dec: SFT v3full trains every passing base trace of step F; its gate source (305 MB) is gitignored.
    def v3full_export(self, rows=40, listed=None):
        verilog = self.export / "competition" / "verilog"
        train_dir = verilog / "data" / "train"
        source_dir = train_dir / "base-think-full600"
        source_dir.mkdir(parents=True, exist_ok=True)
        source = source_dir / "base_think_full600.jsonl"
        source.write_text('{"task_id": "t", "text": "a trace"}\n')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        (source_dir / "SOURCES.sha256").write_text(
            f"{'0' * 64}  data/train/base-think-full600/other.jsonl\n"
            f"{listed or digest}  data/train/base-think-full600/base_think_full600.jsonl\n# notes\n")
        (train_dir / "lightning_sft_thinking_v3full.jsonl").write_text(
            "".join(json.dumps({"prompt": [{"role": "user", "content": "z" * 20000}]}) + "\n" for _ in range(rows)))
        (train_dir / "sft_thinking_v3full_manifest.json").write_text(json.dumps({"summary": {"sources": [
            {"run": {"completions_file": "data/train/base-think-full600/base_think_full600.jsonl"}}]}}))
        configs = verilog / "configs"
        configs.mkdir(exist_ok=True)
        (configs / "sft-lightning-verilog-lora-v3full.yaml").write_text(
            self.V3_CONFIG.replace("_v3.jsonl", "_v3full.jsonl"))
        return source, digest

    def test_the_v3full_plan_pins_its_untracked_gate_source_by_sha256(self):
        self.v3_export()
        source, digest = self.v3full_export()
        path = "competition/verilog/data/train/base-think-full600/base_think_full600.jsonl"
        g = modal_g_module()
        for packing in (True, False):
            plan = make_sft_plan.build_plan(self.export, None, packing=packing, half="v3full")
            g.verify_plan(plan)
            gate, train = plan["steps"][0][1], plan["steps"][1][1]
            self.assertEqual(gate, make_sft_plan.gate_command(self.export, half="v3full"))
            self.assertIn("--sft-config competition/verilog/configs/sft-lightning-verilog-lora-v3full.yaml ", gate)
            self.assertIn(f"--completions {path} ", gate)
            self.assertEqual(train.endswith(("--packing=false " if not packing else "") + "--output_dir={run}/sft")
                             and "-v3full.yaml" in train, True, train)
            self.assertEqual((plan["checkpoints"], plan["download"], plan["sources_sha256"]), (2, "final", {path: digest}))
            self.assertEqual(g.half_variant(plan["steps"]), "v3full")
            g.verify_sources(plan, self.export)
            approval = plan["approved_cap"]
            self.assertNotIn("quoted_cap", plan)
            self.assertEqual((approval["source"], approval["limit_usd"], approval["train"]),
                             (make_sft_plan.V3FULL_RERUN_SOURCE, "23.79", train))
            self.assertIn("rerun v3-full with a new one-off cap of 23.79 for this rerun only", approval["source"])
            self.assertEqual(plan["memory_guard"], {"step": "sft-ep2-lora", "fraction": 0.95})
            cap = Decimal(approval["cap_usd"])
            with unittest.mock.patch.dict(os.environ, {"G_GPUS": "2"}):
                if not packing:  # the rerun approval is for the same, packed plan only
                    with self.assertRaisesRegex(SystemExit, "packed"):
                        g.verify_budget(float(cap), plan, self.export)
                    continue
                self.assertEqual(g.verify_budget(float(cap), plan, self.export), cap)
                v3 = make_sft_plan.build_plan(self.export, None, v3=True)
                v2_approval = {**approval, "source": make_sft_plan.V2_SOURCE, "limit_usd": "25"}
                for budget, candidate in ((float(cap) + 0.01, plan),  # the launch cap is the quote exactly
                                          (float(cap), {**plan, "approved_cap": {**approval, "train": "other"}}),
                                          (float(cap), {**plan, "approved_cap": {**approval, "limit_usd": "30"}}),
                                          (float(cap), {**plan, "approved_cap": v2_approval}),  # v2's is for v2
                                          (float(cap), {**v3, "approved_cap": approval}),  # and this one for v3full
                                          (float(cap), {**plan, "memory_guard": {"step": "sft-ep2-lora",
                                                                                 "fraction": 0.9}})):  # 95% only
                    with self.assertRaises(SystemExit):
                        g.verify_budget(budget, candidate, self.export)
        self.assertNotIn("sources_sha256", make_sft_plan.build_plan(self.export, None, v3=True), "v3 plans unchanged")
        self.assertEqual(g.half_variant(make_sft_plan.build_plan(self.export, None, v3=True)["steps"]), "v3")
        for bad in ({**plan, "sources_sha256": {}}, {**plan, "sources_sha256": {path: "0" * 64}},
                    {**plan, "sources_sha256": {path: digest, "other": digest}}):
            with self.assertRaises(SystemExit):
                g.verify_sources(bad, self.export)
        source.write_text("changed after the plan was built\n")
        with self.assertRaisesRegex(SystemExit, "does not hash|SOURCES.sha256"):
            g.verify_sources(plan, self.export)
        (source.parent / "SOURCES.sha256").unlink()  # no listing left: the plan's own record still refuses it
        with self.assertRaisesRegex(SystemExit, "does not hash"):
            g.verify_sources(plan, self.export)
        self.v3full_export(listed="f" * 64)  # the committed SOURCES.sha256 names another file
        with self.assertRaisesRegex(SystemExit, "SOURCES.sha256"):
            make_sft_plan.build_plan(self.export, None, half="v3full")
        self.v3full_export(rows=9000)  # past the owner's $23.79
        with self.assertRaisesRegex(SystemExit, r"passes \$23.79"):
            make_sft_plan.build_plan(self.export, None, half="v3full")

    def test_the_v3full_approval_is_spent_by_one_job_only(self):
        g = modal_g_module()
        self.assertIn(make_sft_plan.V3FULL_SOURCE, g.SINGLE_USE)
        self.assertEqual(g.APPROVALS[make_sft_plan.V3FULL_SOURCE], Decimal("23.79"))
        ledger = new_ledger(self.export / "ledger.json", total="180")
        source = make_sft_plan.V3FULL_SOURCE
        budget_ledger.reserve_approved(ledger, "first", "sft", Decimal("23.79"), source, Decimal("23.79"), single=True)
        budget_ledger.hold(ledger, "first", Decimal("7.00"))
        with self.assertRaisesRegex(SystemExit, "one job only"):  # not even the packing-off variant, once used
            budget_ledger.reserve_approved(ledger, "second", "sft", Decimal("1"), source, Decimal("23.79"), single=True)

    def test_the_v3full_rerun_needs_attempt_1_held_and_is_spent_once(self):
        g = modal_g_module()
        rerun = make_sft_plan.V3FULL_RERUN_SOURCE
        self.assertIn(rerun, g.SINGLE_USE)
        self.assertEqual((g.APPROVALS[rerun], g.APPROVAL_VARIANT[rerun]), (Decimal("23.79"), "v3full"))
        self.assertEqual((make_sft_plan.V2_MEMORY_GUARD["fraction"], make_sft_plan.V3FULL_MEMORY_GUARD["fraction"]),
                         (0.9, 0.95), "only v3full moves to 95%")
        ledger = new_ledger(self.export / "ledger.json", total="180")
        with self.assertRaisesRegex(SystemExit, "attempt 1"):  # no attempt 1 in the ledger
            g.verify_rerun_allowed(ledger)
        released = new_ledger(self.export / "released.json", total="180")
        budget_ledger.reserve_approved(released, "a1", "sft", Decimal("23.79"), make_sft_plan.V3FULL_SOURCE,
                                       Decimal("23.79"), single=True)
        budget_ledger.release(released, "a1", "launch exit 1 before renting anything")
        with self.assertRaisesRegex(SystemExit, "attempt 1"):  # a released attempt 1 was never run: no rerun
            g.verify_rerun_allowed(released)
        budget_ledger.reserve_approved(ledger, "attempt1", "sft", Decimal("23.79"), make_sft_plan.V3FULL_SOURCE,
                                       Decimal("23.79"), single=True)
        with self.assertRaisesRegex(SystemExit, "attempt 1"):  # attempt 1 not yet held
            g.verify_rerun_allowed(ledger)
        budget_ledger.hold(ledger, "attempt1", Decimal("3.31"))
        g.verify_rerun_allowed(ledger)
        budget_ledger.reserve_approved(ledger, "rerun", "sft", Decimal("23.79"), rerun, Decimal("23.79"), single=True)
        budget_ledger.hold(ledger, "rerun", Decimal("6.00"))
        with self.assertRaisesRegex(SystemExit, "one job only"):
            budget_ledger.reserve_approved(ledger, "third", "sft", Decimal("1"), rerun, Decimal("23.79"), single=True)

    def test_a_v2_config_without_a_kept_save_per_epoch_is_refused(self):
        for config, pattern in ((self.V2_CONFIG.replace("save_strategy: epoch", "save_strategy: steps"), "save_strategy"),
                                (self.V2_CONFIG.replace("save_total_limit: 3", "save_total_limit: 1"), "save_total_limit"),
                                (self.V2_CONFIG.replace("num_train_epochs: 3\n", ""), "num_train_epochs"),
                                (self.V2_CONFIG.replace("thinking_v2.jsonl", "thinking_kimi.jsonl"), "dataset")):
            with self.subTest(pattern=pattern):
                self.v2_export(config)
                with self.assertRaisesRegex(SystemExit, pattern):
                    make_sft_plan.build_plan(self.export, None, v2=True)

    def test_a_delivery_pattern_is_resolved_on_the_volume_in_checkpoint_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            for step in (100, 25, 50):
                (run / "sft" / f"checkpoint-{step}" / "resume_adapter").mkdir(parents=True)
            (run / "sft" / "checkpoint-75").mkdir()  # no adapter: not delivered
            self.assertEqual(modal_g_module().resolve_deliver(run, ["sft/checkpoint-*/resume_adapter", "report.json"]),
                             [f"sft/checkpoint-{k}/resume_adapter" for k in (25, 50, 100)] + ["report.json"])
            for bad in (["../x"], ["/abs"], ["sft/**/x"]):
                with self.subTest(bad=bad), self.assertRaises(SystemExit):
                    modal_g_verify({"steps": [["render-gate", "check_render_tokens.py"]], "deliver": bad, "gpus": 2})

    def test_a_source_outside_the_export_is_refused(self):
        self.write_manifest("/tmp/elsewhere/kimi.jsonl")
        with self.assertRaisesRegex(SystemExit, "outside the export"):
            make_sft_plan.build_plan(self.export, 2)


class EvalPlans(unittest.TestCase):
    """The base-vs-SFT eval plans: same steps and settings for both models, each pinned to what its job serves."""

    def load(self, plan) -> tuple:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.json"
            path.write_text(json.dumps(plan))
            return sample_job.load_plan(str(path))

    def test_both_models_sample_the_same_slots_with_the_same_settings(self):
        base_serve, base = self.load(make_eval_plan.build_plan("base", [1234, 2234, 3234]))
        sft_serve, sft = self.load(make_eval_plan.build_plan("sft", [1234, 2234, 3234], "20261205-200000-abcdef", 62))
        sample_job.verify_plan(base_serve, base)
        sample_job.verify_plan(sft_serve, sft)
        self.assertEqual(len(base), 6)

        def settings(command):
            cut = {"--model", "--model-revision", "--out"}
            return [x for i, x in enumerate(command) if x not in cut and command[i - 1] not in cut]

        self.assertEqual([settings(c) for _, c in base], [settings(c) for _, c in sft])
        dev = base[0][1]
        self.assertEqual(dev[dev.index("--max-requests") + 1], str(213 * 4))
        self.assertEqual(dev[dev.index("--max-tokens") + 1], "16384")
        self.assertEqual(sft_serve.revision, "/g/runs/20261205-200000-abcdef/sft/checkpoint-62")
        self.assertIn("lightning-sft", sft[0][1])

    def test_one_seed_is_dev_and_val_once_each(self):
        _, steps = self.load(make_eval_plan.build_plan("sft", [1234], "s1", 62))
        caps = [int(c[c.index("--max-requests") + 1]) for _, c in steps]
        self.assertEqual(([label for label, _ in steps], sum(caps)), (["sft-dev-s1234", "sft-val-s1234"], 1252))
        for seeds in ([], [1234, 1234], [99]):
            with self.subTest(seeds=seeds), self.assertRaisesRegex(SystemExit, "--seeds"):
                make_eval_plan.build_plan("base", seeds)
        with self.assertRaisesRegex(SystemExit, "--sft-step"):
            make_eval_plan.build_plan("sft", [1234], "s1", None)

    def test_the_dev_only_fallback_samples_dev_alone(self):
        _, steps = self.load(make_eval_plan.build_plan("base", [1234], sets=["dev"]))
        self.assertEqual([label for label, _ in steps], ["base-dev-s1234"])
        for sets in ([], ["dev", "dev"], ["test"]):
            with self.subTest(sets=sets), self.assertRaisesRegex(SystemExit, "--sets"):
                make_eval_plan.build_plan("base", [1234], sets=sets)

    def test_a_trained_export_is_served_with_the_release_tokenizer(self):
        trained = sample_job.Serve("/g/runs/s/sft", "/g/runs/s/sft", "lightning-sft")
        args = trained.vllm_args()
        self.assertEqual(args[0], "/g/runs/s/sft")
        self.assertEqual(args[args.index("--tokenizer-revision") + 1], sample_job.REVISION)
        self.assertNotIn("--revision", args)
        self.assertEqual(sample_job.BASE.vllm_args()[:3], [sample_job.MODEL, "--revision", sample_job.REVISION])

    def test_a_step_that_records_another_revision_is_refused(self):
        serve, steps = self.load(make_eval_plan.build_plan("sft", [1234], "s1", 5))
        with self.assertRaisesRegex(SystemExit, "this job serves"):
            sample_job.verify_plan(sample_job.BASE, steps)
        with self.assertRaisesRegex(SystemExit, "its folder as its revision"):
            self.load({"serve": {"model": "/g/runs/s1/sft", "revision": "other", "served_name": "x"}, "steps": []})

    def test_a_missing_export_on_the_volume_is_refused_before_renting(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli = Path(tmp) / "modal"
            cli.write_text("#!/bin/sh\necho 'runs/s1/sft/model.safetensors'\n")
            cli.chmod(0o755)
            with unittest.mock.patch.object(paid_preflight, "MODAL_CLI", cli):
                with self.assertRaisesRegex(SystemExit, "lacks \\['config.json'\\]"):
                    paid_preflight.verify_on_volume("halo-chip-g", "runs/s1/sft")
                cli.write_text("#!/bin/sh\necho 'runs/s1/sft/config.json'\n")
                paid_preflight.verify_on_volume("halo-chip-g", "runs/s1/sft")


class EvalLauncher(unittest.TestCase):
    """modal_sample in this process with a fake modal: the worst-case cap, the shared ledger, the launch log and the
    sandbox's hard limits. Isolation and the per-step gate are stubbed here; their refusals are tested above."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.checkout = failing_checkout(cls.root)
        cls.fake = sys.modules["modal"] = fake_modal(cls.root)
        sys.modules.pop("modal_sample", None)
        (cls.root / "plan.json").write_text("[]")
        with unittest.mock.patch.object(sys, "argv", ["modal_sample.py", str(cls.root / "plan.json"), "1"]), \
                unittest.mock.patch.dict(os.environ, {"E_SRC": str(cls.checkout)}):
            cls.s = importlib.import_module("modal_sample")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo, self.ledger = git_repo(self.tmp / "repo"), new_ledger(self.tmp / "budget.json")
        self.runs = self.tmp / "RUNS.jsonl"
        self.runs.touch()
        new_ledger(self.ledger, reservations=[
            {"run": "pair-x-base", "kind": "eval", "cap_usd": "6.50", "charged_usd": None, "pair": "x"}])
        self.marker = self.tmp / "rented"
        self.fake.sandbox_kwargs.clear()
        for mock in (unittest.mock.patch.object(self.s, "verify_isolation", lambda verilog: None),
                     unittest.mock.patch.object(self.s, "verify_steps", lambda verilog, steps: None),
                     unittest.mock.patch.object(self.s, "attest_committed", lambda repo, export: None),
                     unittest.mock.patch.object(self.s, "HERE", self.tmp),
                     unittest.mock.patch.dict(os.environ, {"E_REPO": str(self.repo), "MODAL_MARKER": str(self.marker),
                                                           "HALO_BUDGET_LEDGER": str(self.ledger),
                                                           "HALO_RUNS_LOG": str(self.runs),
                                                           "HALO_RESERVATION": "pair-x-base"})):
            mock.start()
            self.addCleanup(mock.stop)

    def launch(self, plan: dict, cap: str):
        path = self.tmp / "plan.json"
        path.write_text(json.dumps(plan))
        with unittest.mock.patch.object(self.s, "PLAN", path), \
                unittest.mock.patch.object(sys, "argv", ["modal_sample.py", str(path), cap]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.s.main()

    def reservations(self):
        return json.loads(self.ledger.read_text())["reservations"]

    def held(self):
        [held] = [r for r in self.reservations() if r["run"] == "pair-x-base"]
        return held

    def assert_nothing_rented(self):
        self.assertEqual((self.held().get("claimed_by"), self.marker.exists(), self.runs.read_text()), (None, False, ""))

    def test_a_plan_whose_context_cannot_hold_its_answers_is_refused_before_renting(self):
        plan = make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=32768)
        del plan["max_model_len"]
        with self.assertRaisesRegex(SystemExit, "max_model_len"):
            self.launch(plan, "15")
        self.assert_nothing_rented()

    def test_a_plan_whose_worst_case_passes_its_cap_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "worst case"):
            self.launch(make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1), "6.50")
        self.assert_nothing_rented()

    def hand_plan(self, *drop, extra=()):
        """A one-step plan on hand-heldout (the checkout copy here holds no generated sets), without ``drop`` flags
        and with ``extra`` words appended."""
        command = ["--model-revision", sample_job.REVISION, "--tasks", "hand-heldout", "--n", "1", "--seed", "1234",
                   "--max-tokens", "16384", "--max-requests", "7", "--out", "{out}/hand.jsonl"]
        for flag in drop:
            del command[command.index(flag):command.index(flag) + 2]
        return {"serve": {"model": sample_job.MODEL, "revision": sample_job.REVISION, "served_name": sample_job.MODEL},
                "steps": [["hand", "sample", command + list(extra)]]}

    def test_a_priced_flag_missing_repeated_or_disguised_is_refused(self):
        cases = [((flag,), (), "exactly once") for flag in ("--max-requests", "--max-tokens")]
        cases += [((), ("--max-tokens", "32768"), "exactly once"), ((), ("--max-requests", "999"), "exactly once"),
                  ((), ("--max-tokens=32768",), "with '='"), ((), ("--max-tok", "32768"), "abbreviates")]
        for drop, extra, pattern in cases:
            with self.subTest(drop=drop, extra=extra), self.assertRaisesRegex(SystemExit, pattern):
                self.launch(self.hand_plan(*drop, extra=extra), "6.50")
        self.assert_nothing_rented()

    def test_a_launch_claims_its_share_once_logs_each_step_and_limits_the_sandbox(self):
        with self.assertRaisesRegex(SystemExit, "rented"):
            self.launch(self.hand_plan(), "6.50")
        held = self.held()
        lines = [json.loads(l) for l in self.runs.read_text().splitlines()[1:]]
        self.assertEqual([(l["used_for"], l["headline"]["status"], l["headline"]["stamp"]) for l in lines],
                         [("debug", "launched", held["claimed_by"])])
        self.assertEqual(lines[0]["output"], f"halo-chip-e:{held['claimed_by']}/hand.jsonl")
        kwargs = self.fake.sandbox_kwargs
        self.assertEqual((kwargs["cpu"], kwargs["memory"]), ((8.0, 8.0), (49152, 49152)))
        self.assertLessEqual(kwargs["timeout"], 6.50 / self.s.DOLLARS_PER_SECOND)
        self.marker.unlink()
        with self.assertRaisesRegex(SystemExit, "already used"):
            self.launch(self.hand_plan(), "6.50")
        self.assertFalse(self.marker.exists())
        self.assertEqual(len(self.runs.read_text().splitlines()), 2, "the refused second launch is not logged")

    def test_a_finished_launch_records_its_end_on_the_reservation(self):
        sandbox = unittest.mock.Mock(object_id="sb-test", stdout=[], returncode=0,
                                     stderr=unittest.mock.Mock(read=lambda: ""))
        with unittest.mock.patch.object(self.fake.Sandbox, "create", lambda *args, **kwargs: sandbox), \
                unittest.mock.patch.object(self.s.subprocess, "run", lambda *a, **k: unittest.mock.Mock(returncode=0)):
            self.launch(self.hand_plan(), "6.50")
        held = self.held()
        self.assertLessEqual(datetime.datetime.fromisoformat(held["launched_utc"]),
                             datetime.datetime.fromisoformat(held["ended_utc"]))
        sandbox.wait.assert_called_once()

    # Step F rest-450 shard 5: Sandbox.create raised ResourceExhaustedError ("Insufficient capacity") after its claim,
    # so the cap stayed reserved and never recorded an end.
    def refused_create(self, *args, **kwargs):
        self.fake.sandbox_kwargs.update(kwargs)
        raise self.fake.exception.ResourceExhaustedError("Insufficient capacity to create sandbox.")

    def test_a_capacity_refusal_with_no_sandbox_left_releases_the_claim_at_zero(self):
        listed = []
        with unittest.mock.patch.object(self.fake.Sandbox, "create", self.refused_create), \
                unittest.mock.patch.object(self.fake.Sandbox, "list",
                                           lambda **kwargs: listed.append(kwargs) or iter(())), \
                self.assertRaisesRegex(SystemExit, "released at \\$0"):
            self.launch(self.hand_plan(), "6.50")
        held = self.held()
        self.assertEqual((held["charged_usd"], held["charged_basis"]), ("0", "released"))
        self.assertIn("Insufficient capacity", held["released"])
        self.assertEqual(self.fake.sandbox_kwargs["tags"], {"halo_stamp": held["claimed_by"]})
        self.assertEqual(listed[0]["tags"], {"halo_stamp": held["claimed_by"]})
        with self.assertRaisesRegex(SystemExit, "already used|released"):  # a released claim is not launched again
            self.launch(self.hand_plan(), "6.50")

    def test_a_capacity_refusal_with_a_sandbox_left_or_unknown_keeps_the_cap(self):
        orphan = unittest.mock.Mock()
        for listing, pattern in ((lambda **kwargs: iter([orphan]), "still running"),
                                 (unittest.mock.Mock(side_effect=RuntimeError("list failed")), "listing")):
            with self.subTest(pattern=pattern):
                new_ledger(self.ledger, reservations=[
                    {"run": "pair-x-base", "kind": "eval", "cap_usd": "6.50", "charged_usd": None, "pair": "x"}])
                with unittest.mock.patch.object(self.fake.Sandbox, "create", self.refused_create), \
                        unittest.mock.patch.object(self.fake.Sandbox, "list", listing), \
                        self.assertRaisesRegex(SystemExit, pattern):
                    self.launch(self.hand_plan(), "6.50")
                held = self.held()
                self.assertIsNone(held["charged_usd"], "the cap stays reserved")
                self.assertEqual(bool(held.get("ended_utc")), pattern == "still running")
        orphan.terminate.assert_called_once()
        orphan.wait.assert_called_once()

    def test_a_claimed_sft_reservation_is_never_released_as_a_failed_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = new_ledger(Path(tmp) / "budget.json")
            budget_ledger.reserve(ledger, "sft-run", "sft", Decimal("5"))
            budget_ledger.claim(ledger, "sft-run", "sft", Decimal("5"), claimed_by="sft-run")
            with self.assertRaisesRegex(SystemExit, "only an eval"):
                budget_ledger.release_failed_start(ledger, "sft-run", "sft-run", "r")
            self.assertIsNone(budget_ledger.reservation(ledger, "sft-run")["charged_usd"])

    def test_other_create_failures_keep_the_cap_and_release_needs_the_claiming_stamp(self):
        with unittest.mock.patch.object(self.fake.Sandbox, "create",
                                        unittest.mock.Mock(side_effect=RuntimeError("network"))), \
                self.assertRaisesRegex(RuntimeError, "network"):
            self.launch(self.hand_plan(), "6.50")
        held = self.held()
        self.assertIsNone(held["charged_usd"])
        for stamp in ("someone-else", held["claimed_by"]):
            budget_ledger.annotate(self.ledger, "pair-x-base", **({"ended_utc": "x"} if stamp != "someone-else" else {}))
            with self.subTest(stamp=stamp), self.assertRaises(SystemExit):
                budget_ledger.release_failed_start(self.ledger, "pair-x-base", stamp, "r")
        self.assertIsNone(self.held()["charged_usd"])

    def test_an_early_stop_is_reported_as_stopped_not_failed(self):
        printed = []
        sandbox = unittest.mock.Mock(object_id="sb-test", stdout=[], returncode=sample_job.EARLY_STOP_EXIT,
                                     stderr=unittest.mock.Mock(read=lambda: ""))
        with unittest.mock.patch.object(self.fake.Sandbox, "create", lambda *args, **kwargs: sandbox), \
                unittest.mock.patch.object(self.s.subprocess, "run", lambda *a, **k: unittest.mock.Mock(returncode=0)), \
                unittest.mock.patch.object(self.s, "print", create=True,
                                           side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))), \
                self.assertRaises(SystemExit) as stop:
            self.launch(self.hand_plan(), "6.50")
        self.assertEqual(stop.exception.code, sample_job.EARLY_STOP_EXIT, "the stop code reaches the caller")
        self.assertTrue(any("stopped early" in line for line in printed), printed)

    def test_a_job_that_ends_on_its_own_keeps_its_exit_code(self):
        # pilot shard 1 (5178cb): every step exited 0, but the launcher terminated the sandbox the moment its output
        # ended, before the job's own exit was recorded, and reported 137 (SIGKILL)
        class Racing:
            object_id, stdout = "sb-race", []
            stderr = unittest.mock.Mock(read=lambda: "")

            def __init__(sb):
                sb.returncode, sb.calls = None, []

            def poll(sb):
                return sb.returncode

            def terminate(sb):
                sb.calls.append("terminate")
                if sb.returncode is None:
                    sb.returncode = 137

            def wait(sb, raise_on_termination=True):
                sb.calls.append("wait")
                if sb.returncode is None:
                    sb.returncode = 0

        sandbox = Racing()
        with unittest.mock.patch.object(self.fake.Sandbox, "create", lambda *args, **kwargs: sandbox), \
                unittest.mock.patch.object(self.s.subprocess, "run", lambda *a, **k: unittest.mock.Mock(returncode=0)):
            self.launch(self.hand_plan(), "6.50")
        self.assertEqual((sandbox.returncode, sandbox.calls[0]), (0, "wait"), sandbox.calls)
        self.assertIn("ended_utc", self.held())

    def test_a_launch_needs_a_pair_reservation_of_its_cap(self):
        with unittest.mock.patch.dict(os.environ, {"HALO_RESERVATION": ""}), \
                self.assertRaisesRegex(SystemExit, "HALO_RESERVATION"):
            self.launch(self.hand_plan(), "6.50")
        for cap in ("6.49", "6.51"):
            with self.subTest(cap=cap), self.assertRaisesRegex(SystemExit, "holds no eval reservation"):
                self.launch(self.hand_plan(), cap)
        self.assert_nothing_rented()

    def test_a_launch_without_its_runs_log_is_refused(self):
        self.runs.unlink()
        with self.assertRaisesRegex(SystemExit, "HALO_RUNS_LOG"):
            self.launch(self.hand_plan(), "6.50")
        self.assertEqual((self.held().get("claimed_by"), self.marker.exists()), (None, False))


class EvalPair(unittest.TestCase):
    """eval_pair: both shares reserved in one ledger write before either eval starts, or nothing at all."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.ledger = new_ledger(self.tmp / "budget.json", reservations=[
            {"run": "sft", "kind": "sft", "cap_usd": "2.98", "charged_usd": "2.98"}])
        self.started = []
        ledger = self.ledger

        class Popen:
            def __init__(job, command, env):
                self.started.append((command[-2:], env["HALO_RESERVATION"],
                                     json.loads(ledger.read_text())["reservations"]))

            def wait(job):
                return 0

        self.preflighted, self.real_preflight = [], eval_pair.preflight
        for mock in (unittest.mock.patch.object(eval_pair.subprocess, "Popen", Popen),
                     unittest.mock.patch.object(eval_pair, "preflight",
                                                lambda plan, steps: self.preflighted.append(str(plan))),
                     unittest.mock.patch.dict(os.environ, {"HALO_BUDGET_LEDGER": str(self.ledger)}),
                     contextlib.redirect_stdout(io.StringIO())):
            mock.start() if hasattr(mock, "start") else mock.__enter__()
            self.addCleanup(mock.stop if hasattr(mock, "stop") else lambda m=mock: m.__exit__(None, None, None))

    def plans(self, base_tokens=8192, sft_tokens=8192):
        paths = []
        for model, tokens in (("base", base_tokens), ("sft", sft_tokens)):
            plan = make_eval_plan.build_plan(model, [1234], sft_run="20261205-023644-516a25" if model == "sft" else None,
                                             sft_step=110 if model == "sft" else None, sets=["dev"], n=1,
                                             max_tokens=tokens)
            paths.append(self.tmp / f"{model}-{base_tokens}-{sft_tokens}.json")
            paths[-1].write_text(json.dumps(plan))
        return [str(p) for p in paths]

    def test_a_released_reservation_cannot_be_claimed(self):
        new_ledger(self.ledger, total="120", reservations=[
            {"run": "r", "kind": "eval", "cap_usd": "13.36", "charged_usd": None}])
        budget_ledger.release(self.ledger, "r", "launch exit 1 before renting anything")
        with self.assertRaisesRegex(SystemExit, "released"):
            budget_ledger.claim(self.ledger, "r", "eval", Decimal("13.36"), claimed_by="late")
        self.assertNotIn("claimed_by", budget_ledger.reservation(self.ledger, "r"))

    def test_caps_are_released_when_a_launch_cannot_even_start(self):
        paths = self.shard_paths("pilot150-shard", 2)
        new_ledger(self.ledger, total="120", reservations=[])
        started = []

        class Popen:
            def __init__(job, command, env):
                if started:
                    raise OSError("cannot start the second launcher")
                started.append(env["HALO_RESERVATION"])

            def wait(job):
                return 1

        with unittest.mock.patch.object(eval_pair.subprocess, "Popen", Popen), self.assertRaises(OSError):
            eval_pair.main(["--shards", *paths, "13.36"])
        held = json.loads(self.ledger.read_text())["reservations"]
        self.assertEqual([r["charged_usd"] for r in held], ["0", "0"], "both caps freed, nothing was rented")
        self.assertEqual(budget_ledger.committed(json.loads(self.ledger.read_text())), Decimal("0"))

    def test_unclaimed_caps_are_released_in_one_locked_step_skipping_claimed_ones(self):
        new_ledger(self.ledger, total="120", reservations=[
            {"run": r, "kind": "eval", "cap_usd": "13.36", "charged_usd": None} for r in ("a", "b", "c")])
        budget_ledger.claim(self.ledger, "a", "eval", Decimal("13.36"), claimed_by="stamp")
        released = budget_ledger.release_unclaimed(self.ledger, {"a": "exit 0", "b": "exit 1", "c": "exit 1"})
        self.assertEqual(released, ["b", "c"])
        held = {r["run"]: r for r in json.loads(self.ledger.read_text())["reservations"]}
        self.assertEqual((held["a"]["charged_usd"], held["b"]["charged_usd"], held["c"]["charged_usd"]), (None, "0", "0"))
        self.assertEqual(budget_ledger.release_unclaimed(self.ledger, {"b": "again"}), [], "already released: skipped")

    def test_a_claim_landing_during_cleanup_never_leaves_another_cap_held(self):
        paths = self.shard_paths("pilot150-shard", 2)
        new_ledger(self.ledger, total="120", reservations=[])
        real = budget_ledger.reservation
        ledger = self.ledger

        def racing(path, run):  # a launch claims its cap right after the cleanup looked at it
            found = real(path, run)
            if run.endswith("-0") and not found.get("claimed_by"):
                budget_ledger.claim(ledger, run, "eval", Decimal("13.36"), claimed_by="late")
            return found

        class Popen:
            def __init__(job, command, env):
                pass

            def wait(job):
                return 1

        with unittest.mock.patch.object(eval_pair.subprocess, "Popen", Popen), \
                unittest.mock.patch.object(budget_ledger, "reservation", racing):
            eval_pair.main(["--shards", *paths, "13.36"])
        held = {r["run"][-1]: r for r in json.loads(self.ledger.read_text())["reservations"]}
        self.assertEqual(held["1"]["charged_usd"], "0", "the other shard's unused cap is released")

    def test_the_preflight_runs_the_samplers_gate_against_the_export(self):
        passing = HERE / "eval-base-dev-n1-8k.json"
        refused = self.tmp / "dev-shard.json"  # a dev set is sampled whole: every checkout's gate refuses a shard
        plan = json.loads(passing.read_text())
        plan["steps"][0][2] += ["--shard", "0/2"]
        refused.write_text(json.dumps(plan))
        with unittest.mock.patch.dict(os.environ, {"E_SRC": str(bakeoff.VERILOG)}), \
                unittest.mock.patch.object(subprocess, "Popen", REAL_POPEN):
            self.real_preflight(passing, load_plan_steps(passing))
            with self.assertRaisesRegex(SystemExit, "refused before anything was rented"):
                self.real_preflight(refused, load_plan_steps(refused))
        with unittest.mock.patch.dict(os.environ, {"E_SRC": ""}), self.assertRaisesRegex(SystemExit, "E_SRC"):
            self.real_preflight(passing, load_plan_steps(passing))

    def test_both_shares_are_reserved_before_either_starts(self):
        self.assertEqual(eval_pair.main([*self.plans(), "6.01"]), 0)
        (first, run_a, held), (second, run_b, _) = self.started
        self.assertEqual(([first[1], second[1]], run_a.split("-")[-1], run_b.split("-")[-1]),
                         (["6.01", "6.01"], "base", "sft"))
        self.assertEqual(sorted(r["run"] for r in held if r["kind"] == "eval"), sorted([run_a, run_b]),
                         "both reservations exist when the first eval starts")

    def test_a_pair_past_the_night_reserves_nothing_and_starts_nothing(self):
        with self.assertRaisesRegex(SystemExit, "would pass"):
            eval_pair.main([*self.plans(), "6.02"])
        self.assertEqual((self.started, len(json.loads(self.ledger.read_text())["reservations"])), ([], 1))

    def test_a_single_plan_is_reserved_alone_and_matched_to_its_reference(self):
        base, sft = self.plans()
        sft2 = make_eval_plan.build_plan("sft", [1234], sft_run="20261205-999999-abcdef", sft_step=120, sets=["dev"],
                                         n=1, max_tokens=8192)
        (self.tmp / "sft2.json").write_text(json.dumps(sft2))
        self.assertEqual(eval_pair.main(["--single", str(self.tmp / "sft2.json"), "5.48", "--like", sft]), 0)
        [(command, run, held)] = self.started
        self.assertEqual((command, run.startswith("single-")), ([str(self.tmp / "sft2.json"), "5.48"], True))
        self.assertEqual([r["run"] for r in held if r["kind"] == "eval"], [run])
        for argv, pattern in ((["--single", base, sft, "5.48"], "Launch the base"),
                              (["--single", self.plans(16384, 16384)[1], "7.40", "--like", sft], "differ"),
                              ([base, "5.48", "--like", sft], "Launch the base")):
            with self.subTest(argv=argv), self.assertRaisesRegex(SystemExit, pattern):
                eval_pair.main(argv)
        self.assertEqual(len(self.started), 1)

    def test_an_early_stop_is_reported_as_stopped_not_failed(self):
        codes = iter([sample_job.EARLY_STOP_EXIT, 0, 1])

        class Popen:
            def __init__(job, command, env):
                pass

            def wait(job):
                return next(codes)

        out = io.StringIO()
        with unittest.mock.patch.object(eval_pair.subprocess, "Popen", Popen), contextlib.redirect_stdout(out):
            self.assertEqual(eval_pair.main(["--single", self.plans()[0], "5.48"]), sample_job.EARLY_STOP_EXIT)
            self.assertIn("stopped early", out.getvalue())
            new_ledger(self.ledger, reservations=[{"run": "sft", "kind": "sft", "cap_usd": "2.98",
                                                   "charged_usd": "2.98"}])
            self.assertEqual(eval_pair.main(self.plans() + ["6.01"]), 1, "a failure beside it stays a failure")

    def shard_paths(self, name: str, count: int) -> list[str]:
        paths = []
        for i in range(count):  # the committed shard plans (building them runs a subprocess, which this class fakes)
            paths.append(self.tmp / f"{name}{i}.json")
            paths[-1].write_text((HERE / f"f-base-train-think-n4-32k-{name}{i}of{count}.json").read_text())
        return [str(p) for p in paths]

    def test_shards_are_reserved_together_and_launched_in_parallel(self):
        paths = self.shard_paths("pilot150-shard", 2)
        new_ledger(self.ledger, total="120", reservations=[])
        self.assertEqual(eval_pair.main(["--shards", *paths, "13.36"]), 0)
        self.assertEqual([c for c, _, _ in self.started], [[p, "13.36"] for p in paths])
        runs = [run for _, run, _ in self.started]
        held = self.started[0][2]
        self.assertEqual(sorted(r["run"] for r in held), sorted(runs), "every shard reserved before the first starts")
        self.assertEqual(sorted(self.preflighted), sorted(paths))

    def test_only_a_complete_shard_set_of_one_subset_is_launched(self):
        pilot, seven = self.shard_paths("pilot150-shard", 2), self.shard_paths("shard", 7)
        other = json.loads(Path(pilot[1]).read_text())
        command = other["steps"][0][2]
        ids = command[command.index("--task-ids") + 1].split(",")
        command[command.index("--task-ids") + 1] = ",".join(ids[:-1])  # one question fewer: the union differs
        (self.tmp / "other.json").write_text(json.dumps(other))
        new_ledger(self.ledger, total="120", reservations=[])
        for argv, pattern in ((["--shards", pilot[0], "13.36"], "every shard"),
                              (["--shards", pilot[0], pilot[0], "13.36"], "every shard"),
                              (["--shards", *seven[:6], "15"], "every shard"),
                              (["--shards", pilot[0], str(self.tmp / "other.json"), "13.36"], "--task-ids"),
                              (["--shards", pilot[0], seven[1], "15"], "every shard|--task-ids"),
                              (["--shards", *pilot, "13"], "worst case")):
            with self.subTest(argv=argv), self.assertRaisesRegex(SystemExit, pattern):
                eval_pair.main(argv)
        self.assertEqual((self.started, json.loads(self.ledger.read_text())["reservations"]), ([], []))

    def test_a_plan_refused_by_its_preflight_reserves_nothing(self):
        paths = self.shard_paths("pilot150-shard", 2)
        new_ledger(self.ledger, total="120", reservations=[])

        def refuse(plan, steps):
            raise SystemExit("refused before anything was rented: the sampler's gate refused the step")

        with unittest.mock.patch.object(eval_pair, "preflight", refuse), self.assertRaisesRegex(SystemExit, "gate"):
            eval_pair.main(["--shards", *paths, "13.36"])
        self.assertEqual((self.started, json.loads(self.ledger.read_text())["reservations"]), ([], []))

    def test_a_launch_that_rented_nothing_releases_its_reservation(self):
        paths = self.shard_paths("pilot150-shard", 2)
        new_ledger(self.ledger, total="120", reservations=[])
        codes = iter([1, 0])
        ledger = self.ledger

        class Popen:
            def __init__(job, command, env):
                job.run = env["HALO_RESERVATION"]

            def wait(job):
                code = next(codes)
                if code == 0:  # this one rented: modal_sample claimed its reservation first
                    budget_ledger.claim(ledger, job.run, "eval", Decimal("13.36"), claimed_by="stamp")
                return code

        with unittest.mock.patch.object(eval_pair.subprocess, "Popen", Popen):
            self.assertEqual(eval_pair.main(["--shards", *paths, "13.36"]), 1)
        held = json.loads(self.ledger.read_text())["reservations"]
        released = [r for r in held if not r.get("claimed_by")]
        claimed = [r for r in held if r.get("claimed_by")]
        self.assertEqual([(r["charged_usd"], "exit 1" in r["released"]) for r in released], [("0", True)])
        self.assertEqual([r["charged_usd"] for r in claimed], [None], "a run that rented keeps its cap")
        self.assertEqual(budget_ledger.committed(json.loads(self.ledger.read_text())), Decimal("13.36"))

    # Lead, 5 Dec: the SFT v2 epoch evals, each like the base 32k eval, reserved in one write and run in parallel.
    def test_several_singles_like_one_reference_are_reserved_together(self):
        like = HERE / "eval-base-dev-n1-think-32k.json"
        plans = []
        for step in (47, 94):  # the base eval serving two checkpoints (the epoch evals differ only in the model)
            plan = json.loads(like.read_text())
            folder = f"/g/runs/20261205-999999-abcdef/sft/checkpoint-{step}"
            plan["serve"] = {"model": folder, "revision": folder, "served_name": "lightning-sft"}
            plan["steps"][0][2][plan["steps"][0][2].index("--model-revision") + 1] = folder
            plans.append(self.tmp / f"p{step}.json")
            plans[-1].write_text(json.dumps(plan))
        new_ledger(self.ledger, total="120", reservations=[])
        self.assertEqual(eval_pair.main(["--single", *map(str, plans), "11.04", "--like", str(like)]), 0)
        runs = [run for _, run, _ in self.started]
        self.assertEqual(len(set(runs)), 2)
        self.assertEqual(sorted(r["run"] for r in self.started[0][2]), sorted(runs), "both reserved before either starts")
        new_ledger(self.ledger, total="120", reservations=[])
        with self.assertRaisesRegex(SystemExit, "Launch"):
            eval_pair.main(["--single", *map(str, plans), "11.04"])
        self.assertEqual(len(self.started), 2)

    def test_plans_that_differ_beyond_the_model_or_pass_the_cap_are_refused(self):
        for plans, cap, pattern in ((self.plans(16384, 8192), "7.40", "differ in more than the model"),
                                    (self.plans(16384, 16384), "6.01", "worst case")):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, pattern):
                eval_pair.main([*plans, cap])
        self.assertEqual((self.started, len(json.loads(self.ledger.read_text())["reservations"])), ([], 1))


class TrainingMain(unittest.TestCase):
    """modal_G.main in this process with a fake modal: the reservation precedes the spawn, the app id is recorded,
    and spend.json is written even when the remote call fails."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.fake = sys.modules["modal"] = fake_modal(Path(tmp.name))
        sys.modules.pop("modal_G", None)
        with unittest.mock.patch.dict(os.environ, {"G_SRC": tmp.name, "G_GPUS": "2"}):
            cls.g = importlib.import_module("modal_G")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.ledger = new_ledger(self.tmp / "budget.json")
        self.spawned = []
        (self.tmp / "plan.json").write_text("{}")
        stub = unittest.mock.patch.object(self.g, "verify_training_step", lambda steps, half: None)  # TrainingStep
        stub.start()
        self.addCleanup(stub.stop)

        @contextlib.contextmanager
        def run():
            self.g.app.app_id = "ap-test"
            yield

        def spawn(plan, stamp, deadline):
            self.spawned.append(json.loads(self.ledger.read_text())["reservations"])
            return unittest.mock.Mock(get=unittest.mock.Mock(side_effect=RuntimeError("preempted")))

        for mock in (unittest.mock.patch.object(self.g, "verify_plan", lambda plan: ([["render-gate", "gate"]], [])),
                     unittest.mock.patch.object(self.g, "gate_command", lambda export, v2=False, v3=False, v4=False, half=None: "gate"),
                     unittest.mock.patch.object(self.g, "verify_isolation", lambda checkout, timeout=None: None),
                     unittest.mock.patch.object(self.g, "download", lambda remote, local: None),
                     unittest.mock.patch.object(self.g, "HERE", self.tmp),
                     unittest.mock.patch.object(self.g, "train", spawner(spawn)),
                     unittest.mock.patch.object(self.g, "ping", unittest.mock.Mock(spawn=lambda: unittest.mock.Mock(
                         get=lambda timeout=None: "ok"))),
                     unittest.mock.patch.object(self.g.app, "run", run, create=True),
                     unittest.mock.patch.object(self.g.modal, "enable_output", contextlib.nullcontext),
                     unittest.mock.patch.object(sys, "argv", ["modal_G.py", str(self.tmp / "plan.json"), "9.00"]),
                     unittest.mock.patch.dict(os.environ, {"HALO_BUDGET_LEDGER": str(self.ledger), "G_GPUS": "2", "G_SRC": str(self.tmp)}),
                     contextlib.redirect_stdout(io.StringIO())):
            mock.start() if hasattr(mock, "start") else mock.__enter__()
            self.addCleanup(mock.stop if hasattr(mock, "stop") else lambda m=mock: m.__exit__(None, None, None))

    def test_reserved_before_the_spawn_with_its_app_id_and_spend_written_on_failure(self):
        with self.assertRaisesRegex(RuntimeError, "preempted"):
            self.g.main()
        [[at_spawn]] = self.spawned
        self.assertEqual((at_spawn["kind"], at_spawn["cap_usd"], at_spawn["app_id"]), ("sft", "9.00", "ap-test"))
        self.assertEqual(at_spawn["claimed_by"], at_spawn["run"], "claimed before the spawn: never released at $0")
        [spend] = (self.tmp / "G-results").glob("*/spend.json")
        self.assertEqual(spend.parent.name, at_spawn["run"])
        self.assertIn("ended_utc", json.loads(spend.read_text()))

    def test_v6_runs_only_as_the_owner_approved_it(self):
        g, msp = self.g, make_sft_plan
        export = self.tmp / "exp6"
        v3full = "packing: true\nnum_train_epochs: 1\nlearning_rate: 1.0e-04   # upstream\nsave_steps: 0.5\n"
        files = {msp.V3FULL["config"]: v3full, msp.V6["config"]: "# v6\n" + v3full.replace("1.0e-04", "1.5e-04"),
                 msp.V6["rows"]: '{"prompt": []}\n', msp.V6["manifest"]: json.dumps({"summary": {}})}
        for key, text in files.items():
            (export / key).parent.mkdir(parents=True, exist_ok=True)
            (export / key).write_text(text)
        train = f"torchrun --nproc_per_node=2 scripts/training/sft.py {msp.V6['config']} {msp.OUTPUT}"
        pins = {k: msp.sha256_of(export / f) for k, f in
                (("config_sha256", msp.V6["config"]), ("v3full_config_sha256", msp.V3FULL["config"]),
                 ("manifest_sha256", msp.V6["manifest"]), ("rows_sha256", msp.V6["rows"]))}
        plan = {"steps": [["render-gate", "gate"], ["sft-ep2-lora", train]], "gpus": 2, "checkpoints": 2,
                "deliver": [msp.V2_DELIVER], "download": "final",
                "memory_guard": dict(msp.V3FULL_MEMORY_GUARD), "sources_sha256": {"a": "b"},
                "approved_cap": {"source": msp.V6_SOURCE, "epochs": 1, "train": train, "cap_rule": "measured",
                                 **pins}}
        with self.assertRaisesRegex(SystemExit, "V6_PLAN_SHA256"):  # no approved plan digest: nothing runs
            g.verify_v6(plan, export)
        with unittest.mock.patch.object(g, "V6_PLAN_SHA256", msp.plan_sha256(plan)):
            g.verify_v6(plan, export)
        bad = {
            "own one-off": {**plan, "approved_cap": {**plan["approved_cap"], "source": msp.V5_SOURCE}},
            "measured-rate": {**plan, "approved_cap": {**plan["approved_cap"], "cap_rule": "long-row"}},
            "two steps": {**plan, "steps": plan["steps"] + [["x", "y"]]},
            "2 saves": {**plan, "checkpoints": 4},
            "pins its gate sources": {k: v for k, v in plan.items() if k != "sources_sha256"},
            "final adapter only": {**plan, "download": "all"},
            "rows_sha256": {**plan, "approved_cap": {**plan["approved_cap"], "rows_sha256": "0"}},
            "v3full_config_sha256": {**plan, "approved_cap": {**plan["approved_cap"], "v3full_config_sha256": "0"}},
        }
        for msg, p in bad.items():
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg), \
                    unittest.mock.patch.object(g, "V6_PLAN_SHA256", msp.plan_sha256(p)):
                g.verify_v6(p, export)
        with self.assertRaisesRegex(SystemExit, "V6_PLAN_SHA256"):  # another plan than the one approved
            with unittest.mock.patch.object(g, "V6_PLAN_SHA256", msp.plan_sha256(plan)):
                g.verify_v6({**plan, "download": "all"}, export)
        approved = (export / msp.V6["config"]).read_text()
        for text in (approved.replace("1.5e-04", "2.0e-04"),  # another learning rate
                     approved + "warmup_steps: 9\n",  # a second change
                     approved.replace("packing: true", "packing: false")):
            (export / msp.V6["config"]).write_text(text)
            pinned = {**plan, "approved_cap": {**plan["approved_cap"],
                                               "config_sha256": msp.sha256_of(export / msp.V6["config"])}}
            with self.subTest(text=text), self.assertRaisesRegex(SystemExit, "only learning_rate"), \
                    unittest.mock.patch.object(g, "V6_PLAN_SHA256", msp.plan_sha256(pinned)):
                g.verify_v6(pinned, export)
        (export / msp.V6["config"]).write_text(approved)

    def test_the_v6_recipe_is_v3full_with_only_the_learning_rate(self):
        msp = make_sft_plan
        v3full = "a: 1\nlearning_rate: 1.0e-04  # c\nb: 2\n"
        self.assertIsNone(msp.v6_recipe_problem("# note\na: 1\nlearning_rate: 1.5e-04 # v6\nb: 2\n", v3full))
        for v6 in ("a: 1\nlearning_rate: 1.0e-04\nb: 2\n", "a: 1\nlearning_rate: 1.5e-04\nb: 3\n",
                   "a: 1\nlearning_rate: 1.5e-04\n", "a: 1\nb: 2\nlearning_rate: 1.5e-04\n"):
            with self.subTest(v6=v6):
                self.assertIn("only learning_rate", msp.v6_recipe_problem(v6, v3full))
        self.assertIn("no longer sets", msp.v6_recipe_problem("a: 1\n", "a: 1\nlearning_rate: 2.0e-04\n"))

    def test_v5_runs_only_as_the_owner_approved_it(self):
        g, msp = self.g, make_sft_plan
        export = self.tmp / "exp5"
        files = {msp.V5["config"]: "packing: true\nnum_train_epochs: 1\nsave_steps: 0.5\nsave_total_limit: 2\n",
                 msp.V5["rows"]: '{"prompt": []}\n', msp.V5["manifest"]: json.dumps({"parts": [], "summary": {}}),
                 msp.V5["unsolved"]: json.dumps({"tasks": ["t1"]})}
        for key, text in files.items():
            (export / key).parent.mkdir(parents=True, exist_ok=True)
            (export / key).write_text(text)

        def passes(**over):
            (export / msp.V5["row_passes"]).write_text(json.dumps({
                "rows_sha256": msp.sha256_of(export / msp.V5["rows"]),
                "manifest_sha256": msp.sha256_of(export / msp.V5["manifest"]), "rows": 1, "scored": 1,
                "failures": [], "caps": dict(msp.V5_ROW_CAPS),
                "teacher": {"model": "openai/gpt-oss-120b", "tasks": 1,
                            "tasks_sha256": msp.sha256_of(export / msp.V5["unsolved"])}, **over}))
        passes()
        train = f"torchrun --nproc_per_node=2 scripts/training/sft.py {msp.V5['config']} {msp.OUTPUT}"
        pins = {k: msp.sha256_of(export / msp.V5[f]) for k, f in
                (("config_sha256", "config"), ("manifest_sha256", "manifest"), ("row_passes_sha256", "row_passes"),
                 ("unsolved_sha256", "unsolved"))}
        plan = {"steps": [["render-gate", "gate"], ["sft-ep2-lora", train]], "gpus": 2, "checkpoints": 2,
                "deliver": [msp.V2_DELIVER], "download": "final",
                "memory_guard": dict(msp.V3FULL_MEMORY_GUARD), "sources_sha256": {"a": "b"},
                "approved_cap": {"source": msp.V5_SOURCE, "epochs": 1, "train": train, "cap_rule": "measured",
                                 **pins}}
        with self.assertRaisesRegex(SystemExit, "V5_PLAN_SHA256"):  # no approved plan digest: nothing runs
            g.verify_v5(plan, export)
        approved = unittest.mock.patch.object(g, "V5_PLAN_SHA256", msp.plan_sha256(plan))
        approved.start()
        self.addCleanup(approved.stop)
        g.verify_v5(plan, export)
        bad = {
            "own one-off": {**plan, "approved_cap": {**plan["approved_cap"], "source": msp.V3GPTOSS_SOURCE}},
            "measured-rate": {**plan, "approved_cap": {**plan["approved_cap"], "cap_rule": "long-row"}},
            "two steps": {**plan, "steps": plan["steps"] + [["x", "y"]]},
            "2 saves": {**plan, "checkpoints": 4},
            "pins": {k: v for k, v in plan.items() if k != "sources_sha256"},
            "final adapter only": {**plan, "download": "all"},
            "delivers": {**plan, "deliver": ["sft/checkpoint-*"]},
            "config_sha256": {**plan, "approved_cap": {**plan["approved_cap"], "config_sha256": "0"}},
        }
        for msg, p in bad.items():
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg):
                if msg != "own one-off" and msg != "measured-rate":
                    with unittest.mock.patch.object(g, "V5_PLAN_SHA256", msp.plan_sha256(p)):
                        g.verify_v5(p, export)
                else:
                    g.verify_v5(p, export)
        with self.assertRaisesRegex(SystemExit, "V5_PLAN_SHA256"):  # another plan than the one approved
            g.verify_v5({**plan, "download": "all"}, export)
        passes(failures=[{"row": 0, "why": "scores compile_fail"}])
        with self.assertRaisesRegex(SystemExit, "row_passes"):  # its sha256 no longer the approval's
            g.verify_v5(plan, export)
        other = {**plan, "approved_cap": {**plan["approved_cap"], "row_passes_sha256":
                                          msp.sha256_of(export / msp.V5["row_passes"])}}
        with self.assertRaisesRegex(SystemExit, "no failure"), \
                unittest.mock.patch.object(g, "V5_PLAN_SHA256", msp.plan_sha256(other)):
            g.verify_v5(other, export)
        passes()
        approved_list = (export / msp.V5["unsolved"]).read_text()
        (export / msp.V5["unsolved"]).write_text(json.dumps({"tasks": ["t1", "t2"]}))  # a stale or broader list
        self.assertIn("--teacher-tasks", msp.row_passes_problem(export, msp.V5))
        with self.assertRaisesRegex(SystemExit, "unsolved_sha256|teacher-tasks"):
            g.verify_v5(plan, export)
        (export / msp.V5["unsolved"]).write_text(approved_list)
        for text in ("packing: true\nnum_train_epochs: 1\nsave_steps: 0.25\nsave_total_limit: 2\n",
                     "packing: true\nnum_train_epochs: 1\nsave_steps: 0.5\nsave_total_limit: 4\n"):
            (export / msp.V5["config"]).write_text(text)
            with self.subTest(text=text), self.assertRaisesRegex(SystemExit, "half and end"):
                g.verify_v5(plan, export)

    def test_the_measured_cap_is_twice_the_measured_rate(self):
        chars = 40_000_000
        plain = sft_quote.estimate(chars, 1)[1]
        cap = sft_quote.measured_cap(chars, 1)
        self.assertEqual(sft_quote.MEASURED_BOUND_RATIO, Decimal("0.338"))
        self.assertEqual(sft_quote.measured_cap(0, 1), (sft_quote.estimate(0, 1)[1] * Decimal("0.676")).quantize(
            Decimal("0.01"), rounding="ROUND_CEILING"))  # exact decimal ceiling (Astra: float added a cent)
        self.assertGreaterEqual(cap, plain * Decimal("0.676"))
        self.assertLess(cap, plain * Decimal("0.676") + Decimal("0.01"))
        self.assertLess(cap, sft_quote.estimate(chars, 1, sft_quote.LONG_ROW_MARGIN)[1])

    def test_v3gptoss_runs_only_as_the_owner_approved_it(self):
        g, msp = self.g, make_sft_plan
        export = self.tmp / "exp"
        for key, text in ((msp.V3FULL["rows"], "a\nb\na\n"), (msp.V3GPTOSS["config"], "packing: true\nnum_train_epochs: 1\n")):
            (export / key).parent.mkdir(parents=True, exist_ok=True)
            (export / key).write_text(text)
        hard = self.tmp / "hard.json"
        hard.write_text(json.dumps({"tasks": ["h1", "h2"]}))
        gpt = {"origin": "teacher", "source": "model:openai/gpt-oss-120b", "task": "h1", "completion_id": "c1"}
        (export / msp.GPTOSS_TEACHER).parent.mkdir(parents=True, exist_ok=True)
        teacher_rec = {"completion_id": "c1", "source": "model:openai/gpt-oss-120b", "task": "h1",
                       "task_dir": "items/train-seed1/h1", "finish_reason": "stop"}

        def teacher_file(**change):
            data = (json.dumps({**teacher_rec, **change}) + "\n").encode()
            (export / msp.GPTOSS_TEACHER).write_bytes(data)
            plan["sources_sha256"] = {msp.GPTOSS_TEACHER: hashlib.sha256(data).hexdigest()}

        T = json.dumps({"prompt": [{"role": "user", "content": "q"},
                                   {"role": "assistant", "content": "<think>\nx</think>\nGOOD"}]})
        passes = lambda export, task_dir, answer: 1.0 if answer.endswith("GOOD") else 0.0  # noqa: E731

        def write(rows):  # rows: (line, mark) pairs
            (export / msp.V3GPTOSS["rows"]).write_text("".join(line + "\n" for line, _ in rows))
            (export / msp.V3GPTOSS["manifest"]).write_text(json.dumps(
                {"rows": [{"row": i, **mark} for i, (_, mark) in enumerate(rows)]}))

        base = {"origin": "base", "task": "x"}
        good = [("a", base), (T, gpt), ("b", base), ("a", base)]
        train = f"torchrun --nproc_per_node=2 scripts/training/sft.py {msp.V3GPTOSS['config']} {msp.OUTPUT}"
        plan = {"steps": [["render-gate", "gate"], ["sft-ep2-lora", train]], "gpus": 2,
                "memory_guard": dict(msp.V3FULL_MEMORY_GUARD),
                "approved_cap": {"source": msp.V3GPTOSS_SOURCE, "epochs": 1, "train": train}}
        teacher_file()
        write(good)
        g.verify_v3gptoss(plan, export, hard, passes)
        bad_plans = {
            "own one-off": {**plan, "approved_cap": {**plan["approved_cap"], "source": msp.V3FULL_RERUN_SOURCE}},
            "two steps": {**plan, "steps": plan["steps"] + [["extra", "true"]]},
            "1 epoch": {**plan, "memory_guard": {"step": "sft-ep2-lora", "fraction": 0.9}},
        }
        v3full_train = train.replace(msp.V3GPTOSS["config"], msp.V3FULL["config"])
        bad_plans["two steps "] = {**plan, "steps": [plan["steps"][0], ["sft-ep2-lora", v3full_train]]}
        for msg, bad in bad_plans.items():
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg.strip()):
                g.verify_v3gptoss(bad, export, hard, passes)
        for msg, rows in (("unchanged", [("a", base), (T, gpt), ("c", base), ("a", base)]),
                          ("unchanged", [("a", base), (T, gpt), ("b", base)]),
                          ("hard question", [("a", base), (T, {**gpt, "task": "other"}), ("b", base), ("a", base)]),
                          ("gpt-oss", [("a", base), (T, {**gpt, "source": "model:moonshotai/Kimi-K3.1-Pro"}),
                                       ("b", base), ("a", base)]),
                          ("25%", [("a", base), (T, gpt), (T, gpt), ("b", base), ("a", base)])):
            with self.subTest(msg=msg):
                write(rows)
                with self.assertRaisesRegex(SystemExit, msg):
                    g.verify_v3gptoss(plan, export, hard, passes)
        write(good)
        for msg, change in (("no finished", {"task": "h2"}), ("no finished", {"finish_reason": "length"}),
                            ("no finished", {"source": "model:other"})):
            with self.subTest(change=change):
                teacher_file(**change)
                with self.assertRaisesRegex(SystemExit, msg):
                    g.verify_v3gptoss(plan, export, hard, passes)
        teacher_file()
        pins = dict(plan["sources_sha256"])
        for bad_pins in ({}, {msp.GPTOSS_TEACHER: "0" * 64}):
            with self.subTest(pins=bad_pins), self.assertRaisesRegex(SystemExit, "pinned gate source"):
                g.verify_v3gptoss({**plan, "sources_sha256": bad_pins}, export, hard, passes)
        plan["sources_sha256"] = pins
        with self.assertRaisesRegex(SystemExit, "simulator"):
            g.verify_v3gptoss(plan, export, hard, lambda export, task_dir, answer: 0.0)
        (export / msp.V3GPTOSS["config"]).write_text("packing: false\nnum_train_epochs: 1\n")
        with self.assertRaisesRegex(SystemExit, "must pack"):
            g.verify_v3gptoss(plan, export, hard, passes)

    # Owner, 5 Dec (Mac disk nearly full): every checkpoint is verified and recorded on the volume (path, size), but
    # only the one the plan names ("final" or "all") is downloaded.
    def test_deliveries_are_recorded_with_sizes_and_only_the_chosen_one_is_downloaded(self):
        g = modal_g_module()
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            for step, size in ((47, 10), (94, 20), (141, 30)):
                adapter = run / "sft" / f"checkpoint-{step}" / "resume_adapter"
                adapter.mkdir(parents=True)
                (adapter / "adapter.safetensors").write_bytes(b"x" * size)
            paths = g.resolve_deliver(run, ["sft/checkpoint-*/resume_adapter"])
            record = g.delivery_record(run, paths)
        self.assertEqual(record, [{"path": f"sft/checkpoint-{k}/resume_adapter", "bytes": b}
                                  for k, b in ((47, 10), (94, 20), (141, 30))])
        plan = {"epochs": 3, "deliver": ["sft/checkpoint-*/resume_adapter"], "download": "final"}
        self.assertEqual(g.chosen_downloads(record, plan), ["sft/checkpoint-141/resume_adapter"])
        self.assertEqual(g.chosen_downloads(record, {**plan, "download": "all"}), [r["path"] for r in record])
        self.assertEqual(g.chosen_downloads(record, {k: v for k, v in plan.items() if k != "download"}),
                         [r["path"] for r in record], "a plan without the field downloads everything, as before")

    def test_a_run_short_of_its_epoch_checkpoints_fails(self):
        g = modal_g_module()
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            for step in (25, 50):
                (run / "sft" / f"checkpoint-{step}" / "resume_adapter").mkdir(parents=True)
            with self.assertRaisesRegex(SystemExit, "3 epoch checkpoints"):
                g.verify_deliveries(["sft/checkpoint-25/resume_adapter", "sft/checkpoint-50/resume_adapter"],
                                    {"epochs": 3, "deliver": ["sft/checkpoint-*/resume_adapter"]})
            g.verify_deliveries([f"sft/checkpoint-{k}/resume_adapter" for k in (25, 50, 75)],
                                {"epochs": 3, "deliver": ["sft/checkpoint-*/resume_adapter"]})

    def test_a_pattern_delivery_downloads_what_the_run_wrote(self):
        fetched = []

        def download(remote, local):
            fetched.append(remote)
            if remote.endswith("/delivered.json"):
                local.mkdir(parents=True, exist_ok=True)
                (local / "delivered.json").write_text(json.dumps(
                    ["sft/checkpoint-25/resume_adapter", "sft/checkpoint-50/resume_adapter"]))

        with unittest.mock.patch.object(self.g, "verify_deliveries", lambda paths, plan: None):
            self.pattern_delivery(download, fetched)

    def test_only_the_final_checkpoint_is_downloaded(self):
        fetched, printed = [], []

        def download(remote, local):
            fetched.append(remote)
            if remote.endswith("/delivered.json"):
                local.mkdir(parents=True, exist_ok=True)
                (local / "delivered.json").write_text(json.dumps(
                    [{"path": f"sft/checkpoint-{k}/resume_adapter", "bytes": k} for k in (47, 94, 141)]))

        def spawn(plan, stamp, deadline):
            return unittest.mock.Mock(get=lambda: [{"step": "render-gate", "exit": 0, "minutes": 0.1, "tail": ""}])

        plan = {"epochs": 3, "deliver": ["sft/checkpoint-*/resume_adapter"], "download": "final"}
        (self.tmp / "plan.json").write_text(json.dumps(plan))
        with unittest.mock.patch.object(self.g, "verify_plan",
                                        lambda p: ([["render-gate", "gate"]], ["sft/checkpoint-*/resume_adapter"])), \
                unittest.mock.patch.object(self.g, "download", download), \
                unittest.mock.patch.object(self.g, "train", spawner(spawn)), \
                unittest.mock.patch.object(self.g, "print", create=True,
                                           side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))):
            self.g.main()
        stamp = fetched[0].split("/")[1]
        self.assertEqual(fetched, [f"runs/{stamp}/checkpoints.json", f"runs/{stamp}/delivered.json",
                                   f"runs/{stamp}/sft/checkpoint-141/resume_adapter"])
        self.assertTrue(any("checkpoint-47" in line and "stays on the volume" in line for line in printed), printed)
        reports = list((self.tmp / "G-results").glob("*/report.json")) if (self.tmp / "G-results").exists() else \
            list(self.g.HERE.glob(f"G-results/{stamp}/report.json"))
        self.assertEqual([json.loads(r.read_text())[0]["step"] for r in reports], ["render-gate"])  # the returned one

    def pattern_delivery(self, download, fetched):

        def spawn(plan, stamp, deadline):
            return unittest.mock.Mock(get=lambda: [{"step": "render-gate", "exit": 0, "minutes": 0.1, "tail": ""}])

        with unittest.mock.patch.object(self.g, "verify_plan",
                                        lambda plan: ([["render-gate", "gate"]], ["sft/checkpoint-*/resume_adapter"])), \
                unittest.mock.patch.object(self.g, "download", download), \
                unittest.mock.patch.object(self.g, "train", spawner(spawn)):
            self.g.main()
        stamp = fetched[0].split("/")[1]
        self.assertEqual(fetched, [f"runs/{stamp}/checkpoints.json", f"runs/{stamp}/delivered.json",
                                   f"runs/{stamp}/sft/checkpoint-25/resume_adapter",
                                   f"runs/{stamp}/sft/checkpoint-50/resume_adapter"])

    def test_an_image_that_cannot_start_stops_the_launcher_before_the_gpu_job(self):
        # SFT v2 (063239-f2ad50): the image lacked budget_ledger, the job never started and the launcher waited
        def fails(timeout=None):
            raise TimeoutError("no container answered")

        with unittest.mock.patch.object(self.g, "ping", unittest.mock.Mock(spawn=lambda: unittest.mock.Mock(get=fails))), \
                self.assertRaisesRegex(SystemExit, "did not start"):
            self.g.main()
        self.assertEqual(self.spawned, [], "the GPU job is never spawned")
        [spend] = (self.tmp / "G-results").glob("*/spend.json")
        self.assertIn("ended_utc", json.loads(spend.read_text()))

    def test_the_image_ships_every_local_module_the_job_imports(self):
        g = modal_g_module()
        with tempfile.TemporaryDirectory() as tmp:
            shipped = Path(tmp) / "root"
            shipped.mkdir()
            for name in ("modal_G", *g.SHIPPED):
                shutil.copy(HERE / f"{name}.py", shipped / f"{name}.py")
            fake = Path(tmp) / "fake"
            fake.mkdir()
            (fake / "modal.py").write_text(FAKE_MODAL)
            code = f"import sys; sys.path[:0] = [{str(shipped)!r}, {str(fake)!r}]; import modal_G"
            run = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=tmp,
                                 env={"G_GPUS": "2", "PATH": os.environ["PATH"]})
        self.assertEqual(run.returncode, 0, run.stderr[-800:])

    def test_a_reservation_past_the_night_is_refused_before_anything_starts(self):
        new_ledger(self.ledger, reservations=[{"run": "e", "kind": "eval", "cap_usd": "6.01", "charged_usd": None}])
        with self.assertRaisesRegex(SystemExit, "would pass"):
            self.g.main()
        self.assertEqual((self.spawned, (self.tmp / "G-results").exists()), ([], False))
        self.assertEqual(len(json.loads(self.ledger.read_text())["reservations"]), 1)


class TrainingStep(unittest.TestCase):
    """modal_G.verify_training_step: one training step, exactly make_sft_plan's command for the gate's config."""

    def test_only_the_exact_command_for_the_gates_config(self):
        g = modal_g_module()
        cfg = make_sft_plan.V3FULL["config"]
        gate = ["render-gate", f"python3 x/check_render_tokens.py --sft-config {cfg} --sft-rows r"]
        exact = f"torchrun --nproc_per_node=2 scripts/training/sft.py {cfg} {make_sft_plan.OUTPUT}"
        g.verify_training_step([gate, ["sft-ep2-lora", exact]], "v3full")
        g.verify_training_step([gate, ["sft-ep2-lora", exact.replace(f"{cfg} ", f"{cfg} --packing=false ")]],
                               "v3full")
        v5 = make_sft_plan.V5["config"]
        for bad in (exact.replace(cfg, "./" + cfg), exact.replace(cfg, v5), exact + " --learning_rate=1e-3",
                    f"bash -c 'torchrun --nproc_per_node=2 scripts/training/sft.py {v5} {make_sft_plan.OUTPUT}'"):
            with self.subTest(bad=bad), self.assertRaisesRegex(SystemExit, "exactly make_sft_plan's"):
                g.verify_training_step([gate, ["sft-ep2-lora", bad]], "v3full")
        with self.assertRaisesRegex(SystemExit, "exactly make_sft_plan's"):
            g.verify_training_step([gate, ["sft-ep2-lora", exact], ["x", "true"]], "v3full")
        with self.assertRaisesRegex(SystemExit, "only a v2 or half-epoch plan"):  # the generic plan is retired
            g.verify_training_step([["render-gate", "python3 x/check_render_tokens.py --sft-rows r"],
                                    ["sft-ep2-lora", f"torchrun x {v5}"]], None)


class Ledger(unittest.TestCase):
    def test_reserve_settle_and_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = new_ledger(Path(tmp) / "b.json")
            self.assertEqual(budget_ledger.reserve(path, "sft", "sft", Decimal("9")), Decimal("6"))
            with self.assertRaisesRegex(SystemExit, "would pass"):
                budget_ledger.reserve(path, "e1", "eval", Decimal("6.01"))
            with self.assertRaisesRegex(SystemExit, "already holds"):
                budget_ledger.reserve(path, "sft", "sft", Decimal("1"))
            self.assertEqual(budget_ledger.settle(path, "sft", Decimal("4.10")), Decimal("10.90"))
            self.assertEqual(budget_ledger.reserve(path, "e1", "eval", Decimal("5.45")), Decimal("5.45"))
            with self.assertRaisesRegex(SystemExit, "more than its"):
                budget_ledger.settle(path, "e1", Decimal("5.46"))
            self.assertEqual(budget_ledger.committed(json.loads(path.read_text())), Decimal("9.56"))


    def test_a_reservation_must_be_positive_and_finite(self):
        # Astra (v5 launcher, item 6): a negative cap would have raised the headroom left for later jobs.
        with tempfile.TemporaryDirectory() as tmp:
            path = new_ledger(Path(tmp) / "b.json")
            for cap in (Decimal("-5"), Decimal("0"), Decimal("NaN"), Decimal("Infinity"), 5.0):
                with self.subTest(cap=cap), self.assertRaisesRegex(SystemExit, "positive, finite"):
                    budget_ledger.reserve(path, "x", "sft", cap)
                with self.subTest(cap=cap, approved=True), self.assertRaisesRegex(SystemExit, "positive, finite"):
                    budget_ledger.reserve_approved(path, "x", "sft", cap, "src", Decimal("30"), single=True)
            self.assertEqual(json.loads(path.read_text())["reservations"], [])

    def test_a_training_run_whose_end_was_not_confirmed_is_not_held_at_the_clock_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            (here / "G-results" / "r1").mkdir(parents=True)
            spend = {"billed_at_most_usd": 1.0, "ended_utc": "2026-12-06T10:00:00+00:00"}
            reservation = {"run": "r1", "kind": "sft", "launched_utc": "2026-12-06T09:00:00+00:00"}
            with unittest.mock.patch.object(ledger_hold, "HERE", here):
                for termination, ok in (("returned", True), ("unconfirmed", False), (None, False)):
                    record = {**spend, **({"termination": termination} if termination else {})}
                    (here / "G-results" / "r1" / "spend.json").write_text(json.dumps(record))
                    with self.subTest(termination=termination):
                        if ok:
                            self.assertEqual(ledger_hold.upper_bound(reservation, None, None)[0], Decimal("1.00"))
                        else:
                            with self.assertRaisesRegex(SystemExit, "not confirmed"):
                                ledger_hold.upper_bound(reservation, None, None)


class RunDirectory(unittest.TestCase):
    def test_a_run_directory_is_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            out.mkdir()
            (out / "report.json").write_text("earlier")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(sample_job.run_job(out, sample_job.BASE, [], time.time() + 60, 2048), 1)
            self.assertEqual((out / "report.json").read_text(), "earlier")


VAL_32K_USD = "8.01"  # the 32k val plans' worst case (eval_budget.plan_usd)
REAL_POPEN = subprocess.Popen  # some classes here fake it; the real preflight needs the real one


def load_plan_steps(path: Path) -> list:
    return sample_job.load_plan(str(path))[1]


def modal_sample_cap() -> float:
    """modal_sample's MAX_CAP_USD, read from its source (importing it needs Modal)."""
    source = (HERE / "modal_sample.py").read_text()
    return float(source.split("MAX_CAP_USD = ", 1)[1].split()[0])


class StepF(unittest.TestCase):
    def test_the_committed_f_plans_and_their_worst_cases(self):
        quotes = {(1, 4096): "5.85", (1, 8192): "8.07", (2, 4096): "7.85", (2, 8192): "12.08"}
        for (n, tokens), usd in quotes.items():
            path = HERE / f"f-base-train-n{n}-{tokens // 1024}k.json"
            with self.subTest(n=n, tokens=tokens):
                plan = make_f_plan.build_plan(n, tokens)
                self.assertEqual(json.loads(path.read_text()), plan)
                [[_, _, command]] = plan["steps"]
                for flag, value in (("--tasks", "items/train-seed1"), ("--seed", "1234"), ("--thinking", "off"),
                                    ("--max-requests", str(600 * n)), ("--max-tokens", str(tokens))):
                    self.assertEqual(eval_budget.arg(command, flag), value)
                self.assertIn("--token-ids", command)
                self.assertEqual(eval_budget.plan_usd(path), Decimal(usd))
        with self.assertRaises(SystemExit):
            make_f_plan.build_plan(3, 4096)

    def test_the_thinking_on_plans_and_their_worst_cases(self):
        quotes = {(1, 8192): "8.07", (1, 16384): "12.51", (2, 8192): "12.08", (2, 16384): "20.53"}
        for (n, tokens), usd in quotes.items():
            path = HERE / f"f-base-train-think-n{n}-{tokens // 1024}k.json"
            with self.subTest(n=n, tokens=tokens):
                plan = make_f_plan.build_plan(n, tokens, "on")
                self.assertEqual(json.loads(path.read_text()), plan)
                [[_, _, command]] = plan["steps"]
                self.assertEqual((eval_budget.arg(command, "--thinking"), "--token-ids" in command), ("on", True))
                self.assertEqual(eval_budget.plan_usd(path), Decimal(usd))
        for args in ((1, 4096, "on"), (1, 16384, "off")):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                make_f_plan.build_plan(*args)

    # Owner, 5 Dec: step F, base thinking on at 32768, k=4, NVIDIA sampling, max_model_len and the running-share stop.
    def test_the_32k_f_plan(self):
        path = HERE / "f-base-train-think-n4-32k.json"
        plan = make_f_plan.build_plan(4, 32768, "on")
        self.assertEqual(json.loads(path.read_text()), plan)
        [[label, _, command]] = plan["steps"]
        for flag, value in (("--tasks", "items/train-seed1"), ("--n", "4"), ("--seed", "1234"), ("--thinking", "on"),
                            ("--max-tokens", "32768"), ("--max-requests", "2400"), ("--temperature", "1.0"),
                            ("--top-p", "0.95"), ("--stop-file", f"{{out}}/{label}.stop")):
            self.assertEqual(eval_budget.arg(command, flag), value)
        self.assertIn("--token-ids", command)
        self.assertEqual(plan["stop_if_length_share"], {"after": 40, "share": 0.25})
        os.chdir(bakeoff.VERILOG)
        self.assertEqual(plan["max_model_len"], sample_job.prompt_tokens_bound(bakeoff.VERILOG, "items/train-seed1")
                         + 32768)
        self.assertEqual(sample_job.plan_max_model_len(str(path), sample_job.load_plan(str(path))[1], bakeoff.VERILOG),
                         plan["max_model_len"])
        self.assertEqual(eval_budget.plan_usd(path), Decimal("69.52"))
        self.assertGreater(eval_budget.plan_usd(path), Decimal(str(modal_sample_cap())), "one job cannot run it")
        for args in ((4, 16384, "on"), (4, 32768, "off"), (3, 32768, "on")):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                make_f_plan.build_plan(*args)

    # Lead, 5 Dec: step F in 7 question shards, each under the per-job limit, run in parallel.
    def test_the_32k_f_shard_plans(self):
        plans = make_f_plan.build_shard_plans(4, 32768, "on", 7)
        self.assertEqual(len(plans), 7)
        total, shards = 0, []
        for i, plan in enumerate(plans):
            path = HERE / f"f-base-train-think-n4-32k-shard{i}of7.json"
            with self.subTest(shard=i):
                self.assertEqual(json.loads(path.read_text()), plan)
                [[label, _, command]] = plan["steps"]
                size = len(range(i, 600, 7))
                self.assertEqual((eval_budget.arg(command, "--shard"), eval_budget.arg(command, "--max-requests")),
                                 (f"{i}/7", str(size * 4)))
                self.assertEqual(eval_budget.arg(command, "--stop-file"), f"{{out}}/{label}.stop")
                self.assertEqual(eval_budget.arg(command, "--out"), f"{{out}}/{label}.jsonl")
                self.assertLessEqual(eval_budget.plan_usd(path), Decimal(str(modal_sample_cap())))
                self.assertEqual((plan["max_model_len"], plan["stop_if_length_share"]),
                                 (make_f_plan.build_plan(4, 32768, "on")["max_model_len"], {"after": 40, "share": 0.25}))
                whole = make_f_plan.build_plan(4, 32768, "on")["steps"][0][2]
                self.assertEqual([w for w in command if w not in (f"{i}/7", "--shard")],
                                 [w.replace("2400", str(size * 4)).replace("s1234.", f"s1234-shard{i}of7.")
                                  for w in whole], "the whole run's step but for the shard")
                total += size * 4
                shards.append(label)
        self.assertEqual((total, len(set(shards))), (2400, 7))
        for args in ((4, 32768, "on", 1), (4, 32768, "on", 601), (4, 8192, "off", 7)):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                make_f_plan.build_shard_plans(*args)

    # Owner, 5 Dec: step F tonight is a pilot of 150 questions stratified over the 14 families, k=4, in 2 shards.
    def test_the_f_pilot_selection_and_its_shard_plans(self):
        pilot = json.loads((HERE / "f-pilot-150.json").read_text())
        os.chdir(bakeoff.VERILOG)
        taskset = bakeoff.load_taskset("items/train-seed1")
        family = {t.id: t.family for t in taskset.tasks}
        self.assertEqual((pilot["taskset"], pilot["taskset_digest"]), ("items/train-seed1", taskset.digest))
        self.assertEqual(pilot["tasks"], make_f_plan.stratified_subset(taskset.tasks, 150, 4, 1234))
        self.assertEqual(len(pilot["tasks"]), 150)
        self.assertEqual(pilot["tasks"], sorted(set(pilot["tasks"])))
        counts = {f: sum(family[t] == f for t in pilot["tasks"]) for f in sorted(set(family.values()))}
        self.assertEqual(counts, pilot["per_family"])
        self.assertEqual(len(counts), 14)
        sizes = {f: sum(v == f for v in family.values()) for f in counts}
        for f, k in counts.items():
            share = 4 + (150 - 14 * 4) * sizes[f] / 600
            self.assertTrue(4 <= k <= sizes[f] and abs(k - share) < 1, (f, k, share))
        self.assertNotEqual(make_f_plan.stratified_subset(taskset.tasks, 150, 4, 99), pilot["tasks"], "seeded")
        plans = make_f_plan.build_pilot_plans(pilot["tasks"], 2)
        for i, plan in enumerate(plans):
            path = HERE / f"f-base-train-think-n4-32k-pilot150-shard{i}of2.json"
            with self.subTest(shard=i):
                self.assertEqual(json.loads(path.read_text()), plan)
                [[label, _, command]] = plan["steps"]
                for flag, value in (("--task-ids", ",".join(pilot["tasks"])), ("--shard", f"{i}/2"),
                                    ("--max-requests", str(len(pilot["tasks"][i::2]) * 4)), ("--n", "4"),
                                    ("--thinking", "on"), ("--max-tokens", "32768"), ("--temperature", "1.0"),
                                    ("--stop-file", f"{{out}}/{label}.stop")):
                    self.assertEqual(eval_budget.arg(command, flag), value)
                self.assertLessEqual(eval_budget.plan_usd(path), Decimal(str(modal_sample_cap())))
                self.assertEqual(plan["stop_if_length_share"], {"after": 40, "share": 0.25})
        eval_pair.verify_shards([sample_job.load_plan(str(HERE / f"f-base-train-think-n4-32k-pilot150-shard{i}of2.json"))[1]
                                 for i in range(2)])

    # Owner, 5 Dec: full step F samples the 450 train-seed1 questions not in the pilot, at the pilot's seed and
    # settings (the pilot's 150 x 4 are reused), in 6 shards of 75 at the pilot shard's $13.36.
    def test_the_f_rest_is_the_pilot_complement_in_six_shards_like_the_pilot(self):
        pilot = json.loads((HERE / "f-pilot-150.json").read_text())
        rest = json.loads((HERE / "f-rest-450.json").read_text())
        os.chdir(bakeoff.VERILOG)
        taskset = bakeoff.load_taskset("items/train-seed1")
        ids = sorted(t.id for t in taskset.tasks)
        self.assertEqual(rest["tasks"], make_f_plan.rest_ids(taskset, pilot))
        self.assertEqual((len(rest["tasks"]), rest["total"], rest["seed"], rest["taskset_digest"]),
                         (450, 450, 1234, taskset.digest))
        self.assertEqual(sorted(rest["tasks"] + pilot["tasks"]), ids)
        self.assertEqual(rest["excludes"]["sha256"], hashlib.sha256((HERE / "f-pilot-150.json").read_bytes()).hexdigest())
        for bad in ({**pilot, "seed": 1}, {**pilot, "taskset_digest": "0" * 64},
                    {**pilot, "tasks": pilot["tasks"][:-1] + pilot["tasks"][:1]}, {**pilot, "total": 149},
                    {**pilot, "tasks": pilot["tasks"][:-1] + ["not-an-id"]}):
            with self.subTest(bad={k: v for k, v in bad.items() if k != "tasks"}), self.assertRaises(SystemExit):
                make_f_plan.rest_ids(taskset, bad)
        plans = make_f_plan.build_pilot_plans(rest["tasks"], 6, tag="rest")
        pilot_shard = json.loads((HERE / "f-base-train-think-n4-32k-pilot150-shard0of2.json").read_text())
        covered = []
        for i, plan in enumerate(plans):
            path = HERE / f"f-base-train-think-n4-32k-rest450-shard{i}of6.json"
            with self.subTest(shard=i):
                self.assertEqual(json.loads(path.read_text()), plan)
                [[label, _, command]] = plan["steps"]
                self.assertEqual(label, f"base-train-think-n4-32k-rest450-s1234-shard{i}of6")
                for flag, value in (("--task-ids", ",".join(rest["tasks"])), ("--shard", f"{i}/6"),
                                    ("--max-requests", "300"), ("--seed", "1234")):
                    self.assertEqual(eval_budget.arg(command, flag), value)
                [[pilot_label, _, pilot_command]] = pilot_shard["steps"]
                for flag in ("--n", "--thinking", "--max-tokens", "--temperature", "--top-p", "--model-revision",
                             "--tasks"):
                    self.assertEqual(eval_budget.arg(command, flag), eval_budget.arg(pilot_command, flag))
                self.assertIn("--token-ids", command)
                self.assertEqual({k: v for k, v in plan.items() if k != "steps"},
                                 {k: v for k, v in pilot_shard.items() if k != "steps"})
                self.assertEqual(eval_budget.plan_usd(path), Decimal("13.36"))
                covered += rest["tasks"][i::6]
        self.assertEqual(sorted(covered), rest["tasks"])
        self.assertEqual(len(covered), len(set(covered)))
        eval_pair.verify_shards([sample_job.load_plan(str(HERE / f"f-base-train-think-n4-32k-rest450-shard{i}of6.json"))[1]
                                 for i in range(6)])

    def test_the_thinking_on_dev_evals_differ_only_in_the_model(self):
        base = json.loads((HERE / "eval-base-dev-n1-think.json").read_text())
        self.assertEqual(base, make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=16384,
                                                         thinking="on"))
        [[_, _, command]] = base["steps"]
        self.assertEqual((eval_budget.arg(command, "--thinking"), eval_budget.arg(command, "--max-tokens")),
                         ("on", "16384"))
        self.assertEqual(eval_budget.plan_usd(HERE / "eval-base-dev-n1-think.json"), Decimal("7.33"))
        sft2 = make_eval_plan.build_plan("sft", [1234], sft_run="20261205-999999-abcdef", sft_step=120, sets=["dev"],
                                         n=1, max_tokens=16384, thinking="on")
        eval_pair.same_steps([(l, c) for l, _, c in base["steps"]], [(l, c) for l, _, c in sft2["steps"]])
        self.assertNotIn("--thinking", json.dumps(make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1)),
                         "thinking-off plans are unchanged")

    # Owner, 5 Dec: 16384 was our choice; ScaleRTL trains and runs at 32k. Lightning at a9904d24: max_position_embeddings
    # 262144 (config.json), tokenizer model_max_length 262144, no sliding window.
    def test_the_32k_dev_evals_differ_only_in_thinking_and_serve_prompt_plus_32768(self):
        think = json.loads((HERE / "eval-base-dev-n1-think-32k.json").read_text())
        off = json.loads((HERE / "eval-base-dev-n1-off32k.json").read_text())
        self.assertEqual(think, make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=32768,
                                                          thinking="on"))
        self.assertEqual(off, make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=32768,
                                                        thinking="off"))
        [[_, _, command]] = think["steps"]
        self.assertEqual(json.loads(json.dumps(think).replace('"--thinking", "on", ', "")), off)
        for flag, value in (("--tasks", "items/dev-0b63d4ba"), ("--n", "1"), ("--seed", "1234"),
                            ("--max-tokens", "32768"), ("--max-requests", "213"),
                            ("--temperature", "1.0"), ("--top-p", "0.95")):  # owner: NVIDIA's sampling
            self.assertEqual(eval_budget.arg(command, flag), value)
        os.chdir(bakeoff.VERILOG)
        longest = max(sum(len(m["content"].encode()) for m in bakeoff.task_messages(t)) for t in
                      bakeoff.load_taskset("items/dev-0b63d4ba").tasks)
        self.assertGreaterEqual(think["max_model_len"], longest + 32768, "every prompt byte a token, plus 32768")
        self.assertLessEqual(think["max_model_len"], sample_job.MAX_CONTEXT)
        for name, plan in (("think-32k", think), ("off32k", off)):
            path = HERE / f"eval-base-dev-n1-{name}.json"
            self.assertEqual(sample_job.plan_max_model_len(str(path), sample_job.load_plan(str(path))[1]),
                             plan["max_model_len"])
            self.assertEqual(eval_budget.plan_usd(path), Decimal("11.04"))
        sft2 = make_eval_plan.build_plan("sft", [1234], sft_run="20261205-999999-abcdef", sft_step=120, sets=["dev"],
                                         n=1, max_tokens=32768, thinking="on")
        eval_pair.same_steps([(l, c) for l, _, c in think["steps"]], [(l, c) for l, _, c in sft2["steps"]])
        self.assertEqual(sft2["max_model_len"], think["max_model_len"])
        [[_, _, sft2_command]] = sft2["steps"]
        self.assertEqual((eval_budget.arg(sft2_command, "--temperature"), eval_budget.arg(sft2_command, "--top-p")),
                         ("1.0", "0.95"))
        self.assertEqual(sft2["stop_if_length_share"], {"after": 40, "share": 0.25})

    def test_the_32k_plans_stop_early_when_answers_run_past_max_tokens(self):
        for name in ("think-32k", "off32k"):
            path = HERE / f"eval-base-dev-n1-{name}.json"
            with self.subTest(name=name):
                self.assertEqual(json.loads(path.read_text())["stop_if_length_share"], {"after": 40, "share": 0.25})
                self.assertEqual(sample_job.plan_early_stop(str(path)), {"after": 40, "share": 0.25})
        self.assertIsNone(sample_job.plan_early_stop(str(HERE / "eval-base-dev-n1-think.json")))
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ({"after": 0, "share": 0.25}, {"after": 40, "share": 1.0}, {"after": 40}, {"after": "40",
                        "share": 0.25}, [40, 0.25]):
                with self.subTest(bad=bad), self.assertRaisesRegex(SystemExit, "stop_if_length_share"):
                    path = Path(tmp) / "plan.json"
                    path.write_text(json.dumps({"serve": {}, "steps": [], "stop_if_length_share": bad}))
                    sample_job.plan_early_stop(str(path))

    def test_the_served_context_comes_from_the_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            def check(plan):
                path = Path(tmp) / "plan.json"
                path.write_text(json.dumps(plan))
                return sample_job.plan_max_model_len(str(path), sample_job.load_plan(str(path))[1], bakeoff.VERILOG)
            plan16 = make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=16384, thinking="on")
            self.assertEqual(check(plan16), 20480, "a plan up to 16384 without max_model_len keeps 20480")
            plan32 = make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=32768)
            self.assertEqual(check(plan32), plan32["max_model_len"])
            for bad in ({k: v for k, v in plan32.items() if k != "max_model_len"}, {**plan32, "max_model_len": 32768},
                        {**plan32, "max_model_len": 32769},  # Astra: one prompt token
                        {**plan32, "max_model_len": plan32["max_model_len"] - 1},
                        {**plan32, "max_model_len": sample_job.MAX_CONTEXT + 1}, {**plan32, "max_model_len": "40000"}):
                with self.subTest(bad=bad.get("max_model_len")), self.assertRaisesRegex(SystemExit, "max_model_len"):
                    check(bad)
            served = []
            path = Path(tmp) / "plan.json"
            path.write_text(json.dumps(plan32))
            with unittest.mock.patch.object(sys, "argv", ["sample_job.py", tmp, str(path), "0"]), \
                    unittest.mock.patch.object(sample_job, "run_job", lambda *a: served.append(a[4]) or 0):
                sample_job.main()
            self.assertEqual(served, [plan32["max_model_len"]])

    # Lead, 5 Dec: one SFT v2 32k dev eval per epoch checkpoint, each the base 32k thinking-on eval but for the model.
    def test_the_sft2_epoch_evals_match_the_base_32k_eval(self):
        base = json.loads((HERE / "eval-base-dev-n1-think-32k.json").read_text())
        plans = make_eval_plan.build_epoch_plans("20261205-999999-abcdef", [6, 12, 18])
        self.assertEqual(len(plans), 3)
        for step, plan in zip((6, 12, 18), plans):
            folder = f"/g/runs/20261205-999999-abcdef/sft/checkpoint-{step}"
            self.assertEqual(plan["serve"], {"model": folder, "revision": folder, "served_name": "lightning-sft"})
            eval_pair.same_steps([(l, c) for l, _, c in base["steps"]], [(l, c) for l, _, c in plan["steps"]])
            self.assertEqual({k: v for k, v in plan.items() if k not in ("serve", "steps")},
                             {k: v for k, v in base.items() if k not in ("serve", "steps")})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "eval-sft2-dev-n1-think-32k.json"
            make_eval_plan.main(["--model", "sft", "--sft-run", "20261205-999999-abcdef", "--sft-steps", "6,12,18",
                                 "--sets", "dev", "--n", "1", "--max-tokens", "32768", "--thinking", "on",
                                 "--seeds", "1234", "--out", str(out)])
            written = sorted(p.name for p in Path(tmp).iterdir())
            self.assertEqual(written, [f"eval-sft2-dev-n1-think-32k-step{k}.json" for k in (12, 18, 6)])
            for k in (6, 12, 18):
                path = Path(tmp) / f"eval-sft2-dev-n1-think-32k-step{k}.json"
                self.assertEqual(eval_budget.plan_usd(path), Decimal("11.04"))

    # Lead, 5 Dec: val at the 32k settings, base and SFT v2 step 38, identical but for the model.
    def test_the_32k_val_pair_differs_only_in_the_model(self):
        stamp = "20261205-063946-603463"
        base = json.loads((HERE / "eval-base-val-n1-think-32k.json").read_text())
        sft = json.loads((HERE / f"eval-sft2-val-n1-think-32k-{stamp}-step38.json").read_text())
        self.assertEqual(base, make_eval_plan.build_plan("base", [1234], sets=["val"], n=1, max_tokens=32768,
                                                         thinking="on"))
        self.assertEqual(sft, make_eval_plan.build_plan("sft", [1234], stamp, 38, ["val"], 1, 32768, "on"))
        self.assertEqual(sft["serve"]["model"], f"/g/runs/{stamp}/sft/checkpoint-38")
        eval_pair.same_steps([(l, c) for l, _, c in base["steps"]], [(l, c) for l, _, c in sft["steps"]])
        self.assertEqual({k: v for k, v in base.items() if k not in ("serve", "steps")},
                         {k: v for k, v in sft.items() if k not in ("serve", "steps")})
        [[_, _, command]] = base["steps"]
        for flag, value in (("--tasks", "items/val-seed4"), ("--n", "1"), ("--seed", "1234"), ("--thinking", "on"),
                            ("--max-tokens", "32768"), ("--max-requests", "100"), ("--temperature", "1.0"),
                            ("--top-p", "0.95")):
            self.assertEqual(eval_budget.arg(command, flag), value)
        self.assertEqual(base["stop_if_length_share"], {"after": 40, "share": 0.25})
        self.assertEqual(base["max_model_len"], sample_job.prompt_tokens_bound(bakeoff.VERILOG, "items/val-seed4") + 32768)
        self.assertEqual(eval_budget.plan_usd(HERE / "eval-base-val-n1-think-32k.json"), Decimal(VAL_32K_USD))
        self.assertEqual(eval_budget.plan_usd(HERE / f"eval-sft2-val-n1-think-32k-{stamp}-step38.json"),
                         Decimal(VAL_32K_USD))
        with tempfile.TemporaryDirectory() as tmp:
            make_eval_plan.main(["--model", "sft", "--sft-run", stamp, "--sft-steps", "38", "--sets", "val", "--n", "1",
                                 "--max-tokens", "32768", "--thinking", "on", "--seeds", "1234",
                                 "--out", f"{tmp}/v.json"])
            self.assertEqual(json.loads(Path(f"{tmp}/v-step38.json").read_text()), sft)
            with self.assertRaisesRegex(SystemExit, "--sft-steps"):
                make_eval_plan.main(["--model", "sft", "--sft-run", stamp, "--sft-steps", "38", "--sets", "dev,val",
                                     "--n", "1", "--max-tokens", "32768", "--thinking", "on", "--seeds", "1234",
                                     "--out", f"{tmp}/w.json"])

    def test_epoch_evals_never_fall_back_to_the_16k_thinking_off_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            for missing in (["--max-tokens", "32768"], ["--thinking", "on"]):
                argv = ["--model", "sft", "--sft-run", "s", "--sft-steps", "6", "--sets", "dev", "--n", "1",
                        "--max-tokens", "32768", "--thinking", "on", "--seeds", "1234", "--out", f"{tmp}/e.json"]
                i = argv.index(missing[0])
                del argv[i:i + 2]
                with self.subTest(missing=missing), self.assertRaisesRegex(SystemExit, "--sft-steps"):
                    make_eval_plan.main(argv)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_the_val_pair_matches_the_dev_runs_but_for_the_set(self):
        for model, extra in (("base", {}), ("sft", {"sft_run": "20261205-023644-516a25", "sft_step": 110})):
            val = json.loads((HERE / f"eval-{model}-val-n1-8k.json").read_text())
            dev = json.loads((HERE / f"eval-{model}-dev-n1-8k.json").read_text())
            self.assertEqual(val, make_eval_plan.build_plan(model, [1234], sets=["val"], n=1, max_tokens=8192, **extra))
            swapped = json.dumps(dev).replace("items/dev-0b63d4ba", "items/val-seed4").replace(
                f"{model}-dev-s1234", f"{model}-val-s1234").replace('"213"', '"100"')
            self.assertEqual(json.loads(swapped), val)
            self.assertEqual(eval_budget.plan_usd(HERE / f"eval-{model}-val-n1-8k.json"), Decimal("4.72"))

    def test_the_sft2_eval_differs_from_the_sft_eval_only_in_the_checkpoint(self):
        sft = json.loads((HERE / "eval-sft-dev-n1-8k.json").read_text())
        sft2 = make_eval_plan.build_plan("sft", [1234], sft_run="20261205-999999-abcdef", sft_step=120,
                                         sets=["dev"], n=1, max_tokens=8192)
        folder = "/g/runs/20261205-999999-abcdef/sft/checkpoint-120"
        old = sft["serve"]["model"]
        self.assertEqual(json.loads(json.dumps(sft).replace(old, folder)), sft2)


FAKE_SAMPLER = r"""
import json, sys, time
from pathlib import Path
out, finishes, stop, code_after_stop = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), int(sys.argv[4])
arrivals = Path(str(out) + ".arrivals.jsonl")
inflight, i, stopped = [], 0, False
with out.open("a") as f, arrivals.open("a") as log:
    while inflight or (not stopped and i < len(finishes)):
        while not stopped and i < len(finishes) and len(inflight) < 3:  # the dispatcher checks before each job
            if stop.exists():
                stopped = True
                break
            inflight.append(i)
            i += 1
        if not inflight:
            break
        j = inflight.pop(0)  # requests in flight finish and are written once
        reason = "length" if finishes[j] == "L" else "stop"
        f.write(json.dumps({"sample_index": j, "finish_reason": reason}) + "\n")
        f.flush()
        log.write(json.dumps({"task": "t", "sample_index": j, "finish_reason": reason}) + "\n")
        log.flush()
        time.sleep(0.002)
print("sampler done")
sys.exit(code_after_stop if stopped and i < len(finishes) else 0)
"""


class EarlyStop(unittest.TestCase):
    """The 32k evals' rule (owner; lead, 5 Dec): after every handled answer, once at least 40 have completed, more
    than 25% of all completed at finish_reason length writes the step's stop file; the sampler sends nothing new and
    writes its in-flight answers once, and only its STOPPED_EXIT after that file is an early stop (exit 3)."""
    RULE = {"after": 40, "share": 0.25}

    def run_fake(self, finishes: str, code_after_stop=3, poll=0.3):
        with tempfile.TemporaryDirectory() as tmp:
            out, stop = Path(tmp) / "a.jsonl", Path(tmp) / "a.stop"
            command = [sys.executable, "-c", FAKE_SAMPLER, str(out), finishes, str(stop), str(code_after_stop),
                       "--out", str(out), "--stop-file", str(stop)]
            logged = io.StringIO()
            with contextlib.redirect_stdout(logged):
                code, output, early = sample_job.run_step(command, self.RULE, dict(os.environ), poll=poll)
            lines = [json.loads(line) for line in out.read_text().splitlines()]
            return code, output, early, lines, logged.getvalue(), stop.exists()

    def test_the_share_is_checked_after_every_handled_answer_even_between_polls(self):
        # 11 of the first 40 cut, then normal answers before the poll: the share passed 25% at the 40th answer
        code, _, early, lines, logged, stopped = self.run_fake("L" * 11 + "S" * 600)
        self.assertTrue(stopped, "the stop file is written")
        self.assertEqual((early["completed"], early["length"]), (40, 11))
        self.assertEqual(code, sample_job.SAMPLER_STOPPED_EXIT)
        self.assertLess(len(lines), 611)
        self.assertEqual(len({r["sample_index"] for r in lines}), len(lines), "every answer written once")
        self.assertIn('"completed": 40', logged)

    def test_a_share_that_stays_at_or_under_25_percent_runs_to_the_end(self):
        code, output, early, lines, logged, stopped = self.run_fake("L" * 10 + "S" * 30 + ("S" * 3 + "L") * 15,
                                                                    poll=0.05)
        self.assertEqual((code, early, stopped, len(lines)), (0, None, False, 100))
        self.assertIn("sampler done", output)
        counts = [json.loads(line.split(" ", 1)[1]) for line in logged.splitlines() if line.startswith("EARLY_STOP")]
        self.assertEqual([c["completed"] for c in counts], [40, 50, 60, 70, 80, 90, 100], "counts every 10")

    def test_a_share_that_passes_25_percent_later_stops(self):
        code, _, early, lines, _, stopped = self.run_fake("S" * 60 + "L" * 400)
        self.assertTrue(stopped)
        self.assertEqual((early["completed"], early["length"]), (81, 21), "21 of 81 is the first share over 25%")
        self.assertEqual(code, sample_job.SAMPLER_STOPPED_EXIT)
        self.assertLess(len(lines), 460)

    def test_any_other_exit_after_the_stop_file_is_a_failure(self):
        code, _, early, _, _, stopped = self.run_fake("L" * 300, code_after_stop=1)
        self.assertTrue(stopped)
        self.assertEqual((code, early), (1, None))

    def test_a_stop_exit_without_the_jobs_stop_file_is_not_an_early_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, stop = Path(tmp) / "a.jsonl", Path(tmp) / "a.stop"
            stop.touch()  # not written by the job
            command = [sys.executable, "-c", FAKE_SAMPLER, str(out), "S" * 50, str(stop), "3", "--out", str(out),
                       "--stop-file", str(stop)]
            with contextlib.redirect_stdout(io.StringIO()):
                code, _, early = sample_job.run_step(command, self.RULE, dict(os.environ), poll=0.05)
        self.assertEqual((code, early), (3, None))

    def test_torn_or_unreadable_arrival_lines_are_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl.arrivals.jsonl"
            whole = "".join(json.dumps({"finish_reason": "length"}) + "\n" for _ in range(39))
            path.write_text(whole + '{"finish_reason": "len')  # the 40th is still being written
            self.assertEqual(len(sample_job.complete_arrivals(path)), 39)
            self.assertIsNone(sample_job.judge(sample_job.complete_arrivals(path), self.RULE))
            path.write_text(whole + "not json\n" + json.dumps({"finish_reason": "stop"}) + "\n")
            verdict = sample_job.judge(sample_job.complete_arrivals(path), self.RULE)
            self.assertEqual((verdict["completed"], verdict["length"]), (40, 39))

    def test_the_stop_code_matches_the_sampler(self):
        sampler = sys.modules.get("eval.sample_completions") or importlib.import_module("eval.sample_completions")
        self.assertEqual(sample_job.SAMPLER_STOPPED_EXIT, sampler.STOPPED_EXIT)

    def test_a_rule_needs_every_sample_step_to_carry_a_stop_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = make_eval_plan.build_plan("base", [1234], sets=["dev"], n=1, max_tokens=32768)
            [[_, _, command]] = plan["steps"]
            i = command.index("--stop-file")
            del command[i:i + 2]
            path = Path(tmp) / "plan.json"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(SystemExit, "--stop-file"):
                sample_job.plan_early_stop(str(path))


class SftEvals(unittest.TestCase):
    """chip/sft-evals.sh <stamp> <checkpoints>: the dev evals of an SFT run's delivered checkpoints (v2: 3, v3: 2)."""

    def run_script(self, delivered, expected, *extra, env=None):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        tmp = root / "plans"  # not created beforehand: the script makes it
        stamp = "20261205-999999-abcdef"
        (root / "G-results" / stamp).mkdir(parents=True)
        (root / "G-results" / stamp / "delivered.json").write_text(json.dumps(delivered))
        run = subprocess.run(["bash", str(HERE / "sft-evals.sh"), stamp, str(expected), *extra], capture_output=True,
                             text=True,
                             env={**os.environ, "SFT2_RESULTS": str(root / "G-results"), "SFT2_OUT": str(tmp),
                                  "E_SRC": str(bakeoff.VERILOG), "VERILOG_DIR": str(bakeoff.VERILOG), **(env or {})})
        return run, tmp, stamp

    def test_the_eval_plans_come_from_the_delivered_checkpoints(self):
        base = json.loads((HERE / "eval-base-dev-n1-think-32k.json").read_text())
        for steps, delivered in (((47, 94, 141), [f"sft/checkpoint-{k}/resume_adapter" for k in (47, 94, 141)]),
                                 ((13, 25), [{"path": f"sft/checkpoint-{k}/resume_adapter", "bytes": 9} for k in (13, 25)])):
            with self.subTest(steps=steps):
                run, tmp, stamp = self.run_script(delivered, len(steps))
                self.assertEqual(run.returncode, 0, run.stderr[-800:])
                for step in steps:
                    path = tmp / f"eval-sft-dev-n1-think-32k-{stamp}-step{step}.json"
                    plan = json.loads(path.read_text())
                    folder = f"/g/runs/{stamp}/sft/checkpoint-{step}"
                    self.assertEqual(plan["serve"], {"model": folder, "revision": folder, "served_name": "lightning-sft"})
                    eval_pair.same_steps([(l, c) for l, _, c in base["steps"]], [(l, c) for l, _, c in plan["steps"]])
                    self.assertEqual(eval_budget.plan_usd(path), Decimal("11.04"))
                self.assertEqual(len(list(tmp.glob("eval-sft-*.json"))), len(steps))
                self.assertIn("estimate only", run.stdout)

    def test_val_plans_follow_the_base_val_eval_and_launch_at_its_cap(self):
        base = json.loads((HERE / "eval-base-val-n1-think-32k.json").read_text())
        bin_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_dir, ignore_errors=True)
        fake = bin_dir / "python"
        fake.write_text(f"#!/bin/sh\necho \"$@\" > {bin_dir / 'called'}\n")
        fake.chmod(0o755)
        run, tmp, stamp = self.run_script([{"path": f"sft/checkpoint-{k}/resume_adapter", "bytes": 1} for k in (79, 157)],
                                          2, "val", "--go", env={"MODAL_PYTHON": str(fake)})
        self.assertEqual(run.returncode, 0, run.stderr[-800:])
        for step in (79, 157):
            path = tmp / f"eval-sft-val-n1-think-32k-{stamp}-step{step}.json"
            plan = json.loads(path.read_text())
            eval_pair.same_steps([(l, c) for l, _, c in base["steps"]], [(l, c) for l, _, c in plan["steps"]])
            self.assertEqual(eval_budget.plan_usd(path), Decimal("8.01"))
        called = (bin_dir / "called").read_text().split()
        self.assertEqual(called[-3:], ["8.01", "--like", "eval-base-val-n1-think-32k.json"])
        self.assertNotEqual(self.run_script([], 2, "test")[0].returncode, 0, "only dev or val")

    def test_any_other_count_is_refused(self):
        for delivered, expected in (([], 2), (["sft/checkpoint-47/resume_adapter"], 2),
                                    (["report.json"] * 2, 2), ([f"sft/checkpoint-{k}/resume_adapter" for k in (1, 2)], 3)):
            with self.subTest(delivered=delivered, expected=expected):
                run, tmp, _ = self.run_script(delivered, expected)
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(list(tmp.glob("eval-sft-*.json")), [])

    def test_go_launches_eval_pair_with_the_modal_python(self):
        bin_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_dir, ignore_errors=True)
        fake = bin_dir / "python"
        fake.write_text(f"#!/bin/sh\necho \"$@\" > {bin_dir / 'called'}\n")
        fake.chmod(0o755)
        run, tmp, stamp = self.run_script([f"sft/checkpoint-{k}/resume_adapter" for k in (13, 25)], 2, "--go",
                                          env={"MODAL_PYTHON": str(fake)})
        self.assertEqual(run.returncode, 0, run.stderr[-800:])
        called = (bin_dir / "called").read_text().split()
        self.assertEqual(called[:2], ["eval_pair.py", "--single"])
        self.assertEqual(called[-3:], ["11.04", "--like", "eval-base-dev-n1-think-32k.json"])
        self.assertEqual(len(called), 7)
        self.assertIn('MODAL_PYTHON="${MODAL_PYTHON:-$HOME/.modal-venv/bin/python}"', (HERE / "sft-evals.sh").read_text())


class Ceiling(unittest.TestCase):
    def test_the_ceiling_is_the_stated_credit_and_reservations_stop_at_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = new_ledger(Path(tmp) / "b.json", reservations=[
                {"run": "old", "kind": "sft", "cap_usd": "9.00", "charged_usd": "2.98"}])
            self.assertEqual(budget_ledger.set_ceiling(path, Decimal("40"), "owner, 5 Dec 11:00 UTC"),
                             Decimal("37.02"))
            ledger = json.loads(path.read_text())
            self.assertEqual(("total_usd" in ledger, ledger["ceiling_usd"]), (False, "40"))
            self.assertEqual(budget_ledger.reserve(path, "f", "eval", Decimal("20.53")), Decimal("16.49"))
            with self.assertRaisesRegex(SystemExit, "would pass the \\$40 budget"):
                budget_ledger.reserve(path, "e", "eval", Decimal("16.50"))
            for usd, source in ((Decimal("-1"), "x"), (Decimal("10"), " ")):
                with self.subTest(usd=usd), self.assertRaises(SystemExit):
                    budget_ledger.set_ceiling(path, usd, source)
            ledger["ceiling_source"] = ""
            path.write_text(json.dumps(ledger))
            with self.assertRaisesRegex(SystemExit, "no ceiling_source"):
                budget_ledger.reserve(path, "e", "eval", Decimal("1"))


class LedgerHold(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        launched = "2026-12-05T10:05:44+00:00"
        self.ledger = new_ledger(self.tmp / "budget.json", reservations=[
            {"run": "sft", "kind": "sft", "cap_usd": "9.00", "charged_usd": "2.98"},
            {"run": "a", "kind": "eval", "cap_usd": "6.01", "charged_usd": None, "claimed_by": "x",
             "launched_utc": launched},
            {"run": "b", "kind": "eval", "cap_usd": "6.01", "charged_usd": None, "claimed_by": "y",
             "launched_utc": launched, "ended_utc": "2026-12-05T10:13:44+00:00"},
            {"run": "c", "kind": "sft", "cap_usd": "4.00", "charged_usd": None, "launched_utc": launched}])
        for mock in (unittest.mock.patch.dict(os.environ, {"HALO_BUDGET_LEDGER": str(self.ledger)}),
                     unittest.mock.patch.object(ledger_hold, "HERE", self.tmp),
                     contextlib.redirect_stdout(io.StringIO())):
            mock.start() if hasattr(mock, "start") else mock.__enter__()
            self.addCleanup(mock.stop if hasattr(mock, "stop") else lambda m=mock: m.__exit__(None, None, None))

    def charged(self):
        return {r["run"]: (r["charged_usd"], r.get("charged_basis")) for r in json.loads(self.ledger.read_text())[
            "reservations"]}

    def test_holds_at_the_upper_bound_with_its_evidence(self):
        given = ["--ended-utc", "2026-12-05T10:15:38+00:00", "--evidence", "download time"]
        self.assertEqual(ledger_hold.main(["a", "--billed-so-far", "1.79", *given]), 0)
        self.assertEqual(self.charged()["a"], (None, None), "a dry run changes nothing")
        self.assertEqual(ledger_hold.main(["a", "--billed-so-far", "1.79", *given, "--apply"]), 0)
        self.assertEqual(ledger_hold.main(["b", "--billed-so-far", "0", "--apply"]), 0)  # its recorded end
        self.assertEqual((self.charged()["a"], self.charged()["b"]), (("1.80", "upper_bound"), ("1.45", "upper_bound")))
        held = json.loads(self.ledger.read_text())["reservations"][1]["hold_evidence"]
        self.assertEqual((held["seconds"], held["evidence"]), (594.0, "download time"))

    def test_refused_without_an_end_or_below_the_bill_or_charged_twice(self):
        for argv, pattern in ((["a", "--billed-so-far", "0"], "no recorded end"),
                              (["b", "--billed-so-far", "1.46"], "below the"),
                              (["a", "b", "--billed-so-far", "0", "--ended-utc", "2026-12-05T10:00:00+00:00",
                                "--evidence", "e", "--ended-utc", "2026-12-05T10:20:00+00:00", "--evidence", "e"],
                               "before its launch"),
                              (["sft", "--billed-so-far", "0"], "already charged"),
                              (["c", "--billed-so-far", "0"], "no ended_utc")):
            with self.subTest(argv=argv), self.assertRaisesRegex(SystemExit, pattern):
                ledger_hold.main(argv)
        self.assertEqual({run: c for run, (c, _) in self.charged().items()},
                         {"sft": "2.98", "a": None, "b": None, "c": None})

    def test_a_training_run_holds_at_its_spend_bound(self):
        (self.tmp / "G-results" / "c").mkdir(parents=True)
        (self.tmp / "G-results" / "c" / "spend.json").write_text(json.dumps(
            {"billed_at_most_usd": 3.501, "ended_utc": "2026-12-05T10:30:00+00:00", "termination": "returned"}))
        self.assertEqual(ledger_hold.main(["c", "--billed-so-far", "3.10", "--apply"]), 0)
        self.assertEqual(self.charged()["c"], ("3.51", "upper_bound"))


def modal_g_module():
    sys.modules.setdefault("modal", fake_modal(Path(tempfile.gettempdir())))
    with unittest.mock.patch.dict(os.environ, {"G_SRC": tempfile.gettempdir(), "G_GPUS": "2"}):
        return importlib.import_module("modal_G")


def modal_g_verify(plan):
    with unittest.mock.patch.dict(os.environ, {"G_SRC": tempfile.gettempdir(), "G_GPUS": "2"}):
        return modal_g_module().verify_plan(plan)


def fake_modal(tmp: Path):
    """The fake modal module, loaded from source for an in-process import."""
    path = tmp / "fake_modal.py"
    path.write_text(FAKE_MODAL)
    spec = importlib.util.spec_from_file_location("modal", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    unittest.main()
