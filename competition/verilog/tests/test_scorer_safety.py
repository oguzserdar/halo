"""score.py: legal designs the old text scan refused, compile success recorded apart from interface conformance, tool
faults kept apart from candidate faults, exactly-once check indices, bounded output, a scrubbed environment, a killed
process group, the reference preflight and the verified simulator cache."""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402

TASK = "abs_diff8"


def ref() -> str:
    return (score.TASKS / TASK / "ref.v").read_text()


def copy_task(tmp: Path, tb_edit=None) -> Path:
    """A copy of the task whose bench is edited by tb_edit, with meta.json's hash updated to match."""
    d = tmp / TASK
    shutil.copytree(score.TASKS / TASK, d)
    if tb_edit:
        (d / "tb.v").write_text(tb_edit((d / "tb.v").read_text()))
        meta = json.loads((d / "meta.json").read_text())
        meta["sha256"]["tb.v"] = hashlib.sha256((d / "tb.v").read_bytes()).hexdigest()
        (d / "meta.json").write_text(json.dumps(meta))
    return d


class LegalDesigns(unittest.TestCase):
    def test_module_automatic(self):
        v = score.score(TASK, ref().replace(f"module {TASK}", f"module automatic {TASK}", 1))
        self.assertEqual((v["status"], v["reward"]), ("ran", 1.0), v["reason"])

    def test_dollar_in_identifiers_and_constant_queries(self):
        self.assertEqual(score.admission_problems("wire data$reg; assign y = data$reg + $size(a);"), [])
        self.assertEqual(score.admission_problems("wire \\force ; wire \\$display ;"), [])
        self.assertEqual(score.admission_problems("initial $display(1);"), ["system task $display"])
        self.assertEqual(score.admission_problems("x = data $fopen(f);"), ["system task $fopen"])
        design = ref().replace("endmodule", "  wire tmp$x;\n  assign tmp$x = 1'b0;\nendmodule")
        v = score.score(TASK, design)
        self.assertEqual((v["status"], v["reward"]), ("ran", 1.0), v["reason"])


class CompileAndInterface(unittest.TestCase):
    def test_fields(self):
        v = score.score(TASK, ref())
        self.assertEqual((v["compiled"], v["interface_ok"]), (True, True))
        v = score.score(TASK, ref().replace(";", "", 1))
        self.assertEqual((v["status"], v["compiled"], v["interface_ok"]), ("compile_fail", False, None))
        meta = json.loads((score.TASKS / TASK / "meta.json").read_text())
        ports = [f"input [{p['width'] - 1}:0] {p['name']}" for p in meta["inputs"]]
        ports += [f"output [{p['width'] - (i > 0)}:0] {p['name']}" for i, p in enumerate(meta["outputs"])]
        assigns = "".join(f"  assign {p['name']} = 0;\n" for p in meta["outputs"])
        wrong = f"module {TASK}({', '.join(ports)});\n{assigns}endmodule\n"  # one output a bit too wide
        v = score.score(TASK, wrong)
        self.assertEqual((v["status"], v["reward"], v["compiled"], v["interface_ok"]),
                         ("compile_fail", 0.0, True, False), v["reason"])

    def test_broken_compiler_is_a_tool_fault(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "iverilog"
            fake.write_text("#!/bin/sh\necho 'internal error' >&2\nexit 1\n")
            fake.chmod(0o755)
            tools = {**score.simulator(), "iverilog": [str(fake)]}
            with patch.dict(score._simulator, tools), patch.dict(score._reference_ok, clear=True):
                v = score.score(TASK, ref())
        self.assertEqual((v["status"], v["reward"]), ("unscored", None))
        self.assertIn("reference does not compile either", v["reason"])


class BenchOutput(unittest.TestCase):
    def test_each_check_index_exactly_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = copy_task(Path(tmp), lambda tb: tb.replace('nonce, b, ok ?', 'nonce, b / 2, ok ?'))
            v = score.score(d, ref())
        self.assertEqual(v["status"], "unscored")
        self.assertIn("check indices", v["reason"])

    def test_output_is_bounded(self):
        with patch.object(score, "MAX_OUTPUT_BYTES", 64):
            v = score.score(TASK, ref())
        self.assertEqual(v["status"], "unscored")
        self.assertIn("more than 64 bytes", v["reason"])

    def test_environment_is_scrubbed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HF_TOKEN": "secret-token"}):
            result = score._run_once(["/usr/bin/env"], Path(tmp), 10)
        self.assertNotIn("secret-token", result.stdout)
        self.assertNotIn("HF_TOKEN", result.stdout)
        self.assertIn("PATH=", result.stdout)

    def test_timeout_kills_the_process_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            start = time.monotonic()
            result = score._run_once(["/bin/sh", "-c", "sleep 30 & sleep 30"], Path(tmp), 0.5)
        self.assertIsNone(result)
        self.assertLess(time.monotonic() - start, 10)

    def test_output_cap_applies_while_the_tool_runs(self):
        # `yes` never exits by itself: a cap checked after exit would wait for the 20 s limit instead.
        with tempfile.TemporaryDirectory() as tmp, patch.object(score, "MAX_OUTPUT_BYTES", 1 << 16):
            start = time.monotonic()
            result = score._run_once(["/usr/bin/yes"], Path(tmp), 20)
        self.assertTrue(result.overflow)
        self.assertEqual(len(result.stdout), 1 << 16)
        self.assertLess(time.monotonic() - start, 10)

    def test_shared_group_tools_stay_in_the_group_and_die_as_a_tree(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(score.tool_group, {"own": True}):
            score.share_process_group()
            mark = Path(tmp) / "pids"
            script = f"echo $$ $(ps -o pgid= -p $$) > {mark}; sleep 30 & echo $! >> {mark}; wait"
            start = time.monotonic()
            result = score._run_once(["/bin/sh", "-c", script], Path(tmp), 0.5)
            elapsed = time.monotonic() - start
            shell, pgid, grandchild = mark.read_text().split()
        self.assertIsNone(result)
        self.assertLess(elapsed, 10, "a surviving grandchild holds the output pipe open")
        self.assertEqual(int(pgid), os.getpgid(0), "the tool runs in the caller's process group")
        time.sleep(0.2)
        for pid in (shell, grandchild):
            state = subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout.strip()
            self.assertIn(state[:1], ("", "Z"), f"process {pid} survived the tool's timeout")


def candidate() -> str:
    """The reference as a candidate answer: the same circuit, other text."""
    return ref().replace("endmodule", "// candidate copy\nendmodule")


def failing_first(*kinds):
    """A _compile_and_run stand-in: the candidate's first runs return these failure kinds, everything else (later
    candidate runs, every reference run) is the real thing."""
    real, left = score._compile_and_run, list(kinds)

    def run(d, meta, design):
        if left and design != (Path(d) / "ref.v").read_text():
            return {"kind": left.pop(0), "reason": f"injected {kinds}", "seconds": 0.0}
        return real(d, meta, design)
    return run


class TransientToolFailures(unittest.TestCase):
    """A compile or simulation failure that the candidate does not reproduce is the tools', not the design's."""

    def setUp(self):
        score._reference_ok.clear()

    def test_a_failure_that_does_not_recur_is_not_the_design(self):
        for kind in ("compile_fail", "sim_crash", "bad_summary"):
            with self.subTest(kind=kind), patch.object(score, "_compile_and_run", failing_first(kind)):
                v = score.score(TASK, candidate())
            self.assertEqual((v["status"], v["reward"]), ("ran", 1.0), v)
            self.assertIn("retried", v)

    def test_a_different_failure_on_the_retry_is_unscored(self):
        for first, second in (("compile_fail", "sim_crash"), ("sim_crash", "bad_summary")):
            with self.subTest(first=first), patch.object(score, "_compile_and_run", failing_first(first, second)):
                v = score.score(TASK, candidate())
            self.assertEqual((v["status"], v["reward"]), ("unscored", None), v)

    def test_the_same_failure_twice_is_the_design(self):
        with patch.object(score, "_compile_and_run", failing_first("sim_crash", "sim_crash")):
            v = score.score(TASK, candidate())
        self.assertEqual(v["status"], "sim_fail")
        broken = ref().replace("endmodule", "wire x = ;\nendmodule")
        self.assertEqual(score.score(TASK, broken)["status"], "compile_fail")


class CompiledFileCap(unittest.TestCase):
    def test_a_compiled_file_past_the_cap_is_refused_unread(self):
        d, meta = score.load_task(TASK)
        with patch.object(score, "MAX_COMPILED_BYTES", 1000):
            result = score._compile_and_run(d, meta, ref())
        self.assertEqual(result["kind"], "compile_fail")
        self.assertIn("1000 bytes cap", result["reason"])

    def test_a_tool_cannot_write_past_the_file_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = score._run_once(["/bin/dd", "if=/dev/zero", "of=big", "bs=1024", "count=64"], Path(tmp), 10,
                                     file_limit=8192)
            size = (Path(tmp) / "big").stat().st_size
        self.assertNotEqual(result.returncode, 0)
        self.assertLessEqual(size, 2 * 8192)  # the shell's unit is 512 or 1024 bytes


class CeilingFromVectors(unittest.TestCase):
    def test_a_changed_ceiling_or_check_count_is_refused(self):
        for field, delta in (("constant_ceiling_checks", 40), ("constant_ceiling_checks", -1), ("checks", 1)):
            with self.subTest(field=field, delta=delta), tempfile.TemporaryDirectory() as tmp:
                d = copy_task(Path(tmp))
                meta = json.loads((d / "meta.json").read_text())
                meta[field] += delta
                (d / "meta.json").write_text(json.dumps(meta))
                v = score.score(str(d), ref())
                self.assertEqual((v["status"], v["reward"]), ("unscored", None), v)
                self.assertIn("vectors.hex", v["reason"])

    def test_every_hand_task_ceiling_matches_its_vectors(self):
        for meta_path in sorted(score.TASKS.glob("*/meta.json")):
            with self.subTest(task=meta_path.parent.name):
                self.assertIsNone(score.verify_bench(meta_path.parent, json.loads(meta_path.read_text())))


class Preflight(unittest.TestCase):
    def test_preflight_runs_a_reference(self):
        score.require_simulator()
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "vvp"
            fake.write_text("#!/bin/sh\necho 'Icarus Verilog runtime version 13.0'\nexit 0\n")
            fake.chmod(0o755)
            with patch.dict(score._simulator, {**score.simulator(), "vvp": [str(fake)]}):
                with self.assertRaisesRegex(SystemExit, "did not pass its bench"):
                    score.require_simulator()

    def test_preflight_checks_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "iverilog"
            fake.write_text("#!/bin/sh\necho 'Icarus Verilog version 13.0'\nexit 3\n")
            fake.chmod(0o755)
            with patch.dict(score._simulator, {**score.simulator(), "iverilog": [str(fake)]}):
                with self.assertRaisesRegex(SystemExit, "exited 3"):
                    score.require_simulator()


class StagedBundle(unittest.TestCase):
    def test_tampered_cache_is_not_trusted(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            (bundle / "bin").mkdir(parents=True)
            (bundle / "bin" / "tool").write_bytes(b"\x7fELF original")
            first = score._stage_bundle(bundle)
            self.addCleanup(shutil.rmtree, first, True)
            self.assertTrue(os.stat(first / "bin" / "tool").st_mode & stat.S_IXUSR)
            (first / "bin" / "tool").write_bytes(b"\x7fELF tampered")
            second = score._stage_bundle(bundle)
            self.addCleanup(shutil.rmtree, second.parent, True)
            self.assertNotEqual(first, second)
            self.assertEqual((second / "bin" / "tool").read_bytes(), b"\x7fELF original")


if __name__ == "__main__":
    unittest.main()
