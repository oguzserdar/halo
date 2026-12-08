"""funcdedupe.py finds a renamed circuit: at 0b63d4ba's split the held-out zerocount index modes computed the training
family prienc's index, and the check must flag exactly that pair.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import contextlib
import dataclasses
import io
import itertools
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import Future, ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import funcdedupe  # noqa: E402
from tasksets import load_taskset  # noqa: E402
from test_tasksets import generated_set  # noqa: E402
from vgen import machines  # noqa: E402
from vgen.families import FAMILIES, build_item, traffic, vending  # noqa: E402
from vgen.items import identity, item_files, item_rng, write_dir  # noqa: E402


def design(tmp: str, family: str, params: dict, index: int) -> funcdedupe.Design:
    item = build_item(FAMILIES[family], params, item_rng("fd", 1, index, "surface"), item_rng("fd", 1, index, "stimulus"))
    d = Path(tmp) / f"{family}-{index}"
    write_dir(d, item_files(item))
    return funcdedupe.load_dir(d, f"{family}/{index}")


def alive(pid: int) -> bool:
    """True while ``pid`` runs (a zombie, already exited, counts as gone)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


class FunctionalOverlap(unittest.TestCase):
    def test_flags_exactly_the_renamed_priority_encoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            train = [
                design(tmp, "prienc", {"n": 8, "prio": "high", "out": "index"}, 0),
                design(tmp, "prienc", {"n": 8, "prio": "low", "out": "onehot"}, 1),
                design(tmp, "bitcount", {"n": 8, "count": "ones"}, 2),
            ]
            evals = {
                "msb_index": design(tmp, "zerocount", {"n": 8, "mode": "msb_index", "flag": False}, 3),
                "msb_index_flag": design(tmp, "zerocount", {"n": 8, "mode": "msb_index", "flag": True}, 4),
                "lzc": design(tmp, "zerocount", {"n": 8, "mode": "lzc", "flag": False}, 5),
                "gray": design(tmp, "gray", {"n": 8, "dir": "b2g"}, 6),
            }
            got = {}
            for label, e in evals.items():
                _, found, _, _, _ = funcdedupe.compare_one((e, list(enumerate(train))))
                got[label] = sorted((m["train"], m["full"]) for m in found)
            self.assertEqual(got["msb_index"], [("prienc/0", True)])
            # The 1-bit zero flag is a status output: the renamed index still counts as a full match.
            # Its 1-bit zero flag is also the complement of the one-hot encoder's valid flag: a partial match.
            self.assertEqual(got["msb_index_flag"], [("prienc/0", True), ("prienc/1", False)])
            # The count is not the index; only its top bit (set when the input is zero) is ~valid: partial.
            self.assertEqual(got["lzc"], [("prienc/0", False), ("prienc/1", False)])
            self.assertEqual(got["gray"], [])

    def test_common_width_catches_a_leak_at_another_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            train = [
                design(tmp, "prienc", {"n": 8, "prio": "high", "out": "index"}, 0),
                design(tmp, "prienc", {"n": 6, "prio": "low", "out": "index"}, 1),
                design(tmp, "bitcount", {"n": 8, "count": "ones"}, 2),
                design(tmp, "satarith", {"n": 6, "op": "add", "signed": False, "flag": False}, 3),
                design(tmp, "shiftreg", {"w": 4, "mode": "sipo", "dir": "left", "reset_low": False}, 9),
            ]
            evals = [
                design(tmp, "zerocount", {"n": 16, "mode": "msb_index", "flag": True}, 4),
                design(tmp, "zerocount", {"n": 13, "mode": "lsb_index", "flag": False}, 5),
                design(tmp, "zerocount", {"n": 16, "mode": "lzc", "flag": False}, 6),
                design(tmp, "gray", {"n": 16, "dir": "b2g"}, 7),
                design(tmp, "debounce", {"k": 3, "reset_value": 0, "reset_low": False, "edge": "none"}, 8),
            ]
            layers = funcdedupe.run_layers(evals, train, 2)
            caught = funcdedupe.flagged(layers)
            self.assertEqual(caught["same_shape"], set(), "an index at 13 or 16 bits has no same-width training twin")
            self.assertEqual(caught["common_width"], {"zerocount/4", "zerocount/5"})
            trains = {m["eval"]: m["train"] for m in layers["common_width"] if m["full"]}
            self.assertEqual(trains, {"zerocount/4": ["prienc/0"], "zerocount/5": ["prienc/1"]})
            # The operation tag catches every zerocount mode, the count modes too.
            self.assertEqual(caught["operation"], {"zerocount/4", "zerocount/5", "zerocount/6"})
            # debounce has no width parameter and no table; it is simulated against the sequential shiftreg only when
            # their input widths agree, and the coverage report says how the pair was decided either way.
            cov = layers["coverage"]
            decided = {(r[0], r[1]) for key in ("compared", "decided_by_operation") for r in cov[key]}
            self.assertIn(("debounce", "shiftreg"), decided)
            self.assertEqual(cov["undecided"], [])


class SimulatorDiscipline(unittest.TestCase):
    """A bench result counts only after a clean exit and exactly the expected records"""

    EXPECTED = {(0, 0, "y", 0, "q"): 2, (0, 1, "y", 0, "q"): 2, ("y", 0): 3}

    def test_records_must_be_exact(self):
        good = "FD 0 0 y 0 q 00 11\nFD 0 1 y 0 q 10 01\nFW - - y 0 - 101 010\n"
        self.assertEqual(funcdedupe.records("noise\n" + good, self.EXPECTED, "t"),
                         {(0, 0, "y", 0, "q"): (0, 3), (0, 1, "y", 0, "q"): (2, 1), ("y", 0): (5, 2)})
        for label, text in (("missing", "FD 0 0 y 0 q 00 11\nFW - - y 0 - 1 0\n"),
                            ("repeated", good + "FD 0 0 y 0 q 0 1\n"), ("one mask", good.replace("q 10 01", "q 10")),
                            ("non-binary", good.replace("q 10", "q 1x")), ("unexpected", good + "FD 1 0 y 0 q 0 1\n"),
                            ("wire with a candidate", good.replace("FW - -", "FW 0 0")),
                            ("short masks", good.replace("q 10 01", "q 0 1")),
                            ("short wire mask", good.replace("101 010", "01 10"))):
            with self.subTest(label), self.assertRaises(RuntimeError):
                funcdedupe.records(text, self.EXPECTED, "t")

    def test_tool_exit_time_and_output_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            py = [sys.executable, "-c"]
            self.assertEqual(funcdedupe.run_tool(py + ["print('FD 0 0 y q 0')"], tmp, 10, "t"), "FD 0 0 y q 0\n")
            with self.assertRaisesRegex(RuntimeError, "exit 3"):
                funcdedupe.run_tool(py + ["print('FD 0 0 y q 0'); raise SystemExit(3)"], tmp, 10, "t")
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                funcdedupe.run_tool(py + ["import time; time.sleep(5)"], tmp, 1, "t")
            with self.assertRaisesRegex(RuntimeError, "more than"):
                funcdedupe.run_tool(py + [f"print('x' * {funcdedupe.MAX_OUTPUT_BYTES + 1})"], tmp, 10, "t")

    def test_output_cap_stops_a_runaway_tool_while_it_runs(self):
        endless = "import sys\nwhile True:\n    sys.stdout.write('x' * 65536)\n"
        with tempfile.TemporaryDirectory() as tmp:
            start = time.monotonic()
            with self.assertRaisesRegex(RuntimeError, "more than"):
                funcdedupe.run_tool([sys.executable, "-c", endless], tmp, 120, "t")
            self.assertLess(time.monotonic() - start, 30, "stopped at the cap, not at the time limit")
            # Bounded by what the writer can add within one poll, far below an unbounded run.
            self.assertLess((Path(tmp) / "stdout.txt").stat().st_size, 8 * funcdedupe.MAX_OUTPUT_BYTES)

    def test_timeout_kills_the_tools_children(self):
        # The tool starts a child that would outlive it; the time limit must stop both, in a session of its own and in
        # this process's group (score.share_process_group, as funcdedupe.py and isolation.py run).
        for own in (True, False):
            with self.subTest(own_session=own), patch.dict(funcdedupe.tool_group, {"own": own}):
                group = self.check_child_dies_at_timeout()
                self.assertEqual(group == os.getpgrp(), not own, "shared mode runs the tool in this group")

    def check_child_dies_at_timeout(self) -> int:
        """The tool's process group, after checking that its child died at the time limit."""
        with tempfile.TemporaryDirectory() as tmp:
            pidfile, groupfile = Path(tmp) / "child.pid", Path(tmp) / "tool.pgid"
            spawn = (f"import os, subprocess, sys, time\nopen({str(groupfile)!r}, 'w').write(str(os.getpgrp()))\n"
                     f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                     f"open({str(pidfile)!r}, 'w').write(str(p.pid))\ntime.sleep(120)\n")
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                funcdedupe.run_tool([sys.executable, "-c", spawn], tmp, 3, "t")
            child, group = int(pidfile.read_text()), int(groupfile.read_text())
            for _ in range(50):
                if not alive(child):
                    break
                time.sleep(0.1)
            self.assertFalse(alive(child), "the tool's child survived the time limit")
            return group

    def test_a_lost_worker_is_an_error(self):
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("fork")) as pool:
            with self.assertRaisesRegex(RuntimeError, "worker died"):
                list(funcdedupe.pool_map(pool, os._exit, [3]))

    def test_bench_runs_through_the_scorer_command_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = design(tmp, "zerocount", {"n": 8, "mode": "msb_index", "flag": False}, 0)
            t = design(tmp, "prienc", {"n": 8, "prio": "high", "out": "index"}, 1)
            failing = {"iverilog": [sys.executable, "-c", "raise SystemExit(7)"], "vvp": ["true"]}
            with patch.object(funcdedupe, "simulator", return_value=failing):
                with self.assertRaisesRegex(RuntimeError, "compiling the bench: exit 7"):
                    funcdedupe.compare_one((e, [(0, t)]))


def synthetic(name: str, ins: list, expr: str, out: str = "y") -> funcdedupe.Design:
    """A combinational design with 1-bit inputs ``ins`` and one 1-bit output ``out`` = ``expr``."""
    ports = ", ".join([f"input {n}" for n in ins] + [f"output {out}"])
    ref = f"module m_{name} ({ports});\n  assign {out} = {expr};\nendmodule\n"
    words = tuple(range(1 << len(ins)))
    return funcdedupe.Design(name, f"m_{name}", "comb", tuple((n, 1) for n in ins), ((out, 1),), ref, words,
                             frozenset({out}), "synthetic", "", "synthetic")


class LimitsBeforeWork(unittest.TestCase):
    """Limits apply before the work they bound, and an incomplete search is reported"""

    def test_mappings_stream_and_report_incomplete_search(self):
        e = synthetic("e", list("abcde"), "a & ~b")
        t = synthetic("t", list("pqrst"), "p & ~q")
        drawn, permutations = [], itertools.permutations

        def counted(*args):
            for perm in permutations(*args):
                drawn.append(perm)
                yield perm

        with patch.object(funcdedupe.itertools, "permutations", counted):
            maps, total = funcdedupe.bijections(e, t)
        self.assertEqual((len(maps), total), (funcdedupe.MAX_MAPPINGS, 120))
        # Counts permutations taken from the stream, so consuming all 120 up front fails this.
        self.assertLessEqual(len(drawn), funcdedupe.MAX_MAPPINGS + 1, "mappings are drawn lazily")
        _, found, _, incomplete, _ = funcdedupe.compare_one((e, [(0, t)]))
        self.assertEqual(incomplete, [{"eval": "e", "train": "t", "mappings": 120, "tried": 24}])
        self.assertTrue(found and found[0]["full"], "the identity mapping is among the first 24")

    def test_instances_are_batched_with_the_same_verdicts(self):
        e = synthetic("e", ["a", "b"], "a ^ b")
        train = [(k, synthetic(f"t{k}", ["p", "q"], expr)) for k, expr in enumerate(["p ^ q", "p & q", "~(p ^ q)"])]
        _, whole, _, _, _ = funcdedupe.compare_one((e, train))
        with patch.object(funcdedupe, "MAX_INSTANCES", 2), \
                patch.object(funcdedupe, "simulate", wraps=funcdedupe.simulate) as sim:
            _, batched, _, _, _ = funcdedupe.compare_one((e, train))
        self.assertEqual(sim.call_count, 3, "3 candidates x 2 mappings at 2 instances per bench")
        self.assertEqual(batched, whole)
        self.assertEqual([m["train"] for m in whole], ["t0", "t2"], "t2 is the complement of the eval output")

    def test_masks_of_one_bench_at_a_time(self):
        e = synthetic("e", ["a", "b"], "a ^ b")
        train = [(k, synthetic(f"t{k}", ["p", "q"], expr)) for k, expr in enumerate(["p ^ q", "p & q", "~(p ^ q)"])]
        seen = []
        real = funcdedupe.verdict
        with patch.object(funcdedupe, "MAX_INSTANCES", 2), \
                patch.object(funcdedupe, "verdict", side_effect=lambda *a: seen.append(len(a[4])) or real(*a)):
            funcdedupe.compare_one((e, train))
        # One bench holds one candidate's two mappings: 2 comparison records and 1 wire record.
        self.assertEqual(seen, [3, 3, 3])

    def test_pool_results_are_read_within_a_window(self):
        class Inline:
            """A pool that runs each job on submit and counts jobs submitted but not yet read."""
            unread = peak = 0

            def submit(self, fn, job):
                Inline.unread += 1
                Inline.peak = max(Inline.peak, Inline.unread)
                f = Future()
                f.set_result(fn(job))
                return f
        out = []
        with patch.object(funcdedupe, "POOL_WINDOW", 3):
            for r in funcdedupe.pool_map(Inline(), lambda j: j * 2, range(20)):
                Inline.unread -= 1
                out.append(r)
        self.assertEqual(out, [j * 2 for j in range(20)])
        self.assertEqual(Inline.peak, 3)

    def test_run_scratch_is_removed_when_interrupted(self):
        made = []

        def interrupted(evals, pool):
            made.append(funcdedupe.worker_state["scratch"])
            (Path(made[0]) / "fd-bench").mkdir()
            raise KeyboardInterrupt
        e = synthetic("e", ["a", "b"], "a ^ b")
        with patch.object(funcdedupe, "same_shape_layer", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
            funcdedupe.run_layers([e], [synthetic("t", ["p", "q"], "p ^ q")], 1)
        self.assertFalse(Path(made[0]).exists())
        self.assertIsNone(funcdedupe.worker_state["scratch"])
        # SIGTERM becomes SystemExit, so the same cleanup runs on a polite kill.
        code = ("import os, signal, sys, time; sys.path.insert(0, '.'); import funcdedupe\n"
                "funcdedupe.stop_on_sigterm()\ntry:\n    os.kill(os.getpid(), signal.SIGTERM); time.sleep(5)\n"
                "finally:\n    print('cleaned')\n")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (143, "cleaned"))

    def test_common_width_references_are_built_once(self):
        funcdedupe.rebuilt.cache_clear()
        with patch.object(funcdedupe, "build_item", wraps=funcdedupe.build_item) as build:
            rest = '{"out": "index", "prio": "high"}'
            first = funcdedupe.rebuilt("prienc", rest, 7)
            self.assertIs(funcdedupe.rebuilt("prienc", rest, 7), first)
        self.assertEqual(build.call_count, 1)


def built(family: str, params: dict, label: str) -> funcdedupe.Design:
    item = build_item(FAMILIES[family], params, item_rng("fd", 2, 0, "surface"), item_rng("fd", 2, 0, "stimulus"))
    return funcdedupe.design_from_item(item, label)


def renumbered_vending_table(p: dict) -> dict:
    """randfsm parameters for vending's minimal machine with states renumbered, the two coin-code bits swapped and the
    output bits reordered (vend moved from the top bit to the bottom)."""
    m = vending.machine(p)
    block = machines.moore_blocks(m["next"], m["out"])
    reps = {}
    for s, b in enumerate(block):
        reps.setdefault(b, s)
    order = [block[0]] + sorted(set(block) - {block[0]}, reverse=True)
    num = {b: i for i, b in enumerate(order)}
    swap = [0, 2, 1, 3]
    nxt = [[0] * 4 for _ in order]
    for b in order:
        for a in range(4):
            nxt[num[b]][swap[a]] = num[block[m["next"][reps[b]][a]]]
    out = [(o >> 2 & 1) | (o & 3) << 1 for o in (m["out"][reps[b]] for b in order)]
    return {"states": len(order), "nin": 2, "nout": 3, "next": nxt, "out": out, "reset_low": False}


class SharedFunctions(unittest.TestCase):
    """Shared outputs of otherwise different tasks, and one machine split over two ports or packed into one."""

    def test_comparator_less_than_shared_with_abs_diff8(self):
        params = {"flags": ["ne", "lt", "gt"], "n": 8, "signed": False}
        self.assertEqual(identity("compare", params), "d8d4348ea869e60b")
        train = built("compare", params, "train/d8d4348ea869e60b")
        abs_diff8 = next(d for d in funcdedupe.load_set("hand-heldout") if d.name.endswith("/abs_diff8"))
        _, found, _, _, _ = funcdedupe.compare_one((abs_diff8, [(0, train)]))
        # Port names come from the surface draw; the match is the 1-bit unsigned less-than, nothing else.
        self.assertEqual(len(found), 1)
        self.assertFalse(found[0]["full"])
        [(eval_port, train_ports)] = found[0]["outputs"].items()
        self.assertEqual((eval_port, len(train_ports), dict(train.outputs)[train_ports[0]]), ("a_lt_b", 1, 1))

    def test_parity_tree16_shared_with_hamming_decode(self):
        params = {"code": "16_11", "data_order": "desc", "first_at": "msb", "op": "decode"}
        self.assertEqual(identity("hamming", params), "56693f495b1ac66b")
        e = built("hamming", params, "dev/56693f495b1ac66b")
        # parity_tree16 left hand-train for this reason; the detector must still see the shared function.
        parity = funcdedupe.design_of(ROOT / "tasks" / "parity_tree16", "tasks/parity_tree16", "parity", "", "parity")
        _, found, _, _, _ = funcdedupe.compare_one((e, [(0, parity)]))
        # The XOR of all 16 code bits: the decoder's 1-bit overall-parity output equals parity_tree16's parity.
        self.assertEqual(len(found), 1)
        self.assertFalse(found[0]["full"])
        [(eval_port, train_ports)] = found[0]["outputs"].items()
        self.assertEqual((dict(e.outputs)[eval_port], train_ports), (1, ["parity"]))

    def test_secded_corrected_flag_is_bit_0_of_popcount(self):
        params = {"code": "8_4", "data_order": "desc", "first_at": "msb", "op": "decode"}
        self.assertEqual(identity("hamming", params), "2813c82a11fd9b0d")
        e = built("hamming", params, "dev/2813c82a11fd9b0d")
        pop = {"count": "ones", "n": 8}
        self.assertEqual(identity("bitcount", pop), "0c20a751c185da78")
        generated = built("bitcount", pop, "train/0c20a751c185da78")
        hand = next(d for d in funcdedupe.load_set("hand-train") if d.name.endswith("/popcount8"))
        for train in (generated, hand):
            with self.subTest(train.name):
                _, found, _, _, _ = funcdedupe.compare_one((e, [(0, train)]))
                # The decoder's 1-bit corrected flag is the parity of all eight code bits: bit 0 of the 4-bit count.
                self.assertEqual(len(found), 1)
                self.assertFalse(found[0]["full"])
                [(eval_port, out_w)] = [(n, w) for n, w in e.outputs if f"{n}[0]" in found[0]["bits"]]
                self.assertEqual(out_w, 1)
                [count_port] = [n for n, _ in train.outputs]
                self.assertEqual(found[0]["bits"], {f"{eval_port}[0]": [f"{count_port}[0]"]})

    def test_edge_detector_packed_into_one_randfsm_port(self):
        # A legal 4-state randfsm whose 2-bit output packs hand-train edge_detector's rise (bit 0) and fall (bit 1).
        p = {"states": 4, "nin": 1, "nout": 2, "next": [[0, 1], [3, 2], [3, 2], [0, 1]], "out": [0, 1, 0, 2],
             "reset_low": False}
        e = built("randfsm", p, "eval/randfsm")
        edge = next(d for d in funcdedupe.load_set("hand-train") if d.name.endswith("/edge_detector"))
        _, [match], _, _, _ = funcdedupe.compare_one((e, [(0, edge)]))
        [(port, _)] = e.outputs
        self.assertEqual(match["bits"], {f"{port}[0]": ["rise[0]"], f"{port}[1]": ["fall[0]"]})

    def test_a_complement_is_a_match(self):
        # An unsigned comparator with only a greater-or-equal flag: ge = ~(a < b), the complement of a_lt_b.
        params = {"flags": ["eq", "ge"], "n": 8, "signed": False}
        t = built("compare", params, "train/ge")
        abs_diff8 = next(d for d in funcdedupe.load_set("hand-heldout") if d.name.endswith("/abs_diff8"))
        _, [match], _, _, _ = funcdedupe.compare_one((abs_diff8, [(0, t)]))
        ge = [n for n, _ in t.outputs][1]
        self.assertIn(f"~{ge}[0]", match["bits"]["a_lt_b[0]"])
        self.assertIn(f"~{ge}", match["outputs"]["a_lt_b"])
        # Machines: an output and its complement have one signature.
        p = {"states": 3, "nin": 1, "nout": 1, "next": [[0, 1], [2, 0], [2, 1]], "out": [0, 0, 1], "reset_low": False}
        e = built("randfsm", p, "eval/m")
        inverted = built("randfsm", {**p, "out": [1, 1, 0]}, "train/m")
        matches, _, _, _ = funcdedupe.fsm_layer([e], [inverted])
        self.assertEqual([m["full"] for m in matches], [True])

    def test_wire_rule_on_the_hand_sets(self):
        # hamming74_encode.c[6] and bin_to_thermo4.t[7] both equal input bit 3 on all 16 inputs.
        enc = next(d for d in funcdedupe.load_set("hand-heldout") if d.name.endswith("/hamming74_encode"))
        thermo = next(d for d in funcdedupe.load_set("hand-train") if d.name.endswith("/bin_to_thermo4"))
        _, [match], _, _, skipped = funcdedupe.compare_one((enc, [(0, thermo)]))
        self.assertIn("t[7]", match["bits"]["c[6]"], "without the rule every bit is compared")
        self.assertEqual(skipped, [])
        with patch.dict(funcdedupe.worker_state, {"skip_wires": True}):
            _, found, _, _, skipped = funcdedupe.compare_one((enc, [(0, thermo)]))
        self.assertEqual(found, [])
        self.assertIn("c[6]", skipped)

    def test_wire_rule_skips_one_input_copies_and_inverses_only(self):
        rule = {"skip_wires": True}
        for label, expr, texpr in (("copy", "a", "p"), ("inverse", "~a", "~p")):
            with self.subTest(label):
                e, t = synthetic(f"e_{label}", ["a", "b"], expr), synthetic(f"t_{label}", ["p", "q"], texpr)
                _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
                self.assertTrue(found and found[0]["bits"] == {"y[0]": ["y[0]"]}, "compared without the rule")
                with patch.dict(funcdedupe.worker_state, rule):
                    _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
                self.assertEqual((found, skipped), ([], ["y[0]"]), "skipped and reported under the rule")
        for label, expr, texpr in (("xor of two", "a ^ b", "p ^ q"), ("and of two", "a & b", "p & q"),
                                   ("xnor of two", "~(a ^ b)", "~(p ^ q)")):
            with self.subTest(label), patch.dict(funcdedupe.worker_state, rule):
                e, t = synthetic(f"e_{label[:3]}", ["a", "b"], expr), synthetic(f"t_{label[:3]}", ["p", "q"], texpr)
                _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
                self.assertEqual(skipped, [], "a bit of two inputs is never a wire")
                self.assertEqual(found[0]["bits"], {"y[0]": ["y[0]"]})

    def test_wire_proof_covers_every_word_up_to_the_exhaustive_limit(self):
        # A top-bit copy among 15 inputs (the common width at which a Gray encoder's MSB met a priority encoder's top
        # grant) is proved over all 32,768 words and skipped; among 17 inputs nothing proves it, so it still counts.
        rule = {"skip_wires": True}
        for n, proved in ((15, True), (funcdedupe.EXHAUSTIVE_BITS + 1, False)):
            with self.subTest(inputs=n), patch.dict(funcdedupe.worker_state, rule):
                ins_e, ins_t = [f"a{i}" for i in range(n)], [f"p{i}" for i in range(n)]
                e, t = synthetic(f"e_top{n}", ins_e, ins_e[-1]), synthetic(f"t_top{n}", ins_t, ins_t[-1])
                _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
                if proved:
                    self.assertEqual((found, skipped), ([], ["y[0]"]))
                else:
                    self.assertEqual(skipped, [], "an unproved copy is never skipped")
                    self.assertTrue(found, "an unproved copy still counts as a match")
        with patch.dict(funcdedupe.worker_state, rule):
            ins_e, ins_t = [f"a{i}" for i in range(15)], [f"p{i}" for i in range(15)]
            e = synthetic("e_x15", ins_e, f"{ins_e[-1]} ^ {ins_e[-2]}")
            t = synthetic("t_x15", ins_t, f"{ins_t[-1]} ^ {ins_t[-2]}")
            _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
            self.assertEqual(skipped, [], "a bit of two inputs is never a wire, whatever the width")
            self.assertTrue(found)

    def test_every_table_family_yields_its_table(self):
        # A table family whose machine accessor goes missing must fail here, not drop out of the fsm layer silently.
        params = {"traffic": {"green": 2, "yellow": 1, "red": 2, "req": "early", "start": "R", "enc": sorted(
            traffic.ENCODINGS)[0], "reset_low": False},
                  "vending": {"price": 3, "coins": "123", "excess": "change", "reset_low": False},
                  "handshake": {"depth": 1, "w": 1, "empty_data": "zero", "reset_low": False},
                  "rrarb": {"n": 2, "mode": "rotate", "idle": "clear", "order": "up", "start": "first", "out": "onehot",
                            "reset_low": False},
                  "lockarb": {"n": 2, "prio": "low", "lock": "owner", "idle": "clear", "out": "onehot",
                              "reset_low": False},
                  "syncfifo": {"depth": 2, "at_full": "refuse", "at_empty": "refuse", "almost": 0, "count": True,
                               "reset_low": False},
                  "lifo": {"depth": 2, "w": 1, "both": "replace", "count": False, "empty_top": "zero",
                           "reset_low": False},
                  "fourphase": {"sync": 0, "setup": 0, "status": "none", "queue": False, "reset_low": False},
                  "pwm": {"w": 2, "period": 3, "align": "left", "active_low": False, "enable": False,
                          "show_count": False, "reset_low": False}}
        self.assertEqual(set(params), funcdedupe.TABLE_FAMILIES)
        for family, p in params.items():
            with self.subTest(family):
                self.assertIsNotNone(built(family, p, family).table)

    def test_partial_matches_are_flagged(self):
        layers = {"operation": [], "same_shape": [{"eval": "a", "full": False}], "common_width": [],
                  "fsm": [{"eval": "b", "full": True}, {"eval": "b", "full": False}]}
        caught = funcdedupe.flagged(layers)
        self.assertEqual((caught["partial"], caught["fsm"]), ({"a"}, {"b"}))

    def test_vending_machine_found_packed_into_randfsm(self):
        p = {"price": 3, "coins": "123", "excess": "change", "reset_low": False}
        table = renumbered_vending_table(p)
        self.assertEqual(table["states"], 6)
        train = built("vending", p, "train/vending")
        other = built("vending", {**p, "excess": "keep"}, "train/vending-keep")
        e = built("randfsm", table, "eval/randfsm")
        matches, incomplete, _, _ = funcdedupe.fsm_layer([e], [train, other])
        self.assertEqual(incomplete, [])
        self.assertIn({"eval": "eval/randfsm", "train": "train/vending", "full": True, "shared_bits": 3}, matches)
        self.assertFalse(any(m["train"] == "train/vending-keep" and m["full"] for m in matches))


class ResetConventionAndHandMachines(unittest.TestCase):
    """Designs equal up to reset polarity match, and the sequential hand-train tasks enter the machine layer."""

    def test_debounce_twin_under_the_opposite_reset(self):
        params = {"edge": "both", "k": 4, "reset_low": True, "reset_value": 0}
        self.assertEqual(identity("debounce", params), "f01136ab6232fe93")
        dev = built("debounce", params, "dev/f01136ab6232fe93")
        debounce4 = next(d for d in funcdedupe.load_set("hand-heldout") if d.name.endswith("/debounce4"))
        self.assertEqual((dev.reset[1], debounce4.reset[1]), (0, 1), "active-low against active-high")
        _, [match], _, _, _ = funcdedupe.compare_one((debounce4, [(0, dev)]))
        self.assertTrue(match["full"])
        self.assertEqual(match["inputs"][dev.reset[0]], debounce4.reset[0], "reset mapped to reset")

    def test_resets_map_to_each_other(self):
        dev = built("debounce", {"edge": "both", "k": 4, "reset_low": True, "reset_value": 0}, "dev/d")
        debounce4 = next(d for d in funcdedupe.load_set("hand-heldout") if d.name.endswith("/debounce4"))
        maps, total = funcdedupe.bijections(debounce4, dev)
        self.assertEqual((len(maps), total), (1, 1))

    def test_every_sequential_hand_train_task_has_a_table(self):
        hand = {d.name.split("/")[1]: d for d in funcdedupe.load_set("hand-train")}
        with_table = {name for name, d in hand.items() if d.table}
        self.assertEqual(with_table, {"sat_counter4", "fifo4_flags", "edge_detector", "lfsr8_step", "sipo_shift8",
                                      "tick_div5"})
        # The 68af94323b1fde25 randfsm packs edge_detector's rise and fall: the machine layer finds the whole machine,
        # and lfsr8_step's 10 input bits (no generated machine has as many) make no search incomplete.
        p = {"states": 4, "nin": 1, "nout": 2, "next": [[0, 1], [3, 2], [3, 2], [0, 1]], "out": [0, 2, 0, 1],
             "reset_low": False}
        self.assertEqual(identity("randfsm", p), "68af94323b1fde25")
        e = built("randfsm", p, "dev/68af94323b1fde25")
        matches, incomplete, compared, _ = funcdedupe.fsm_layer([e], list(hand.values()))
        self.assertEqual(incomplete, [])
        self.assertIn({"eval": e.name, "train": "hand-train/edge_detector", "full": True, "shared_bits": 2}, matches)
        # Every machine pair is compared by projected signatures, whatever the declared inputs; lfsr8_step reads ten
        # bits, so its signature is never computed against a one-input machine and nothing is incomplete.
        self.assertEqual({t for _, t in compared}, {d.name for d in hand.values() if d.table})

    def test_a_machine_with_an_unused_declared_input_is_found(self):
        # edge_detector's machine with a second declared input bit it never reads (two declared bits, one read).
        edge = [[0, 1], [3, 2], [3, 2], [0, 1]]
        p = {"next": [[edge[s][a & 1] for a in range(4)] for s in range(4)], "out": [0, 2, 0, 1]}
        e = funcdedupe.Design("dev/ignores", "m", "seq", (("rst", 1), ("x", 2)), (("y", 2),), "", (),
                              frozenset({"y"}), "randfsm", "", "fsm_from_table", (2, 2, tuple(map(tuple, p["next"])),
                                                                                    tuple(p["out"])))
        hand = {d.name.split("/")[1]: d for d in funcdedupe.load_set("hand-train")}
        matches, incomplete, _, _ = funcdedupe.fsm_layer([e], [hand["edge_detector"]])
        self.assertEqual([(m["train"], m["full"]) for m in matches], [("hand-train/edge_detector", True)])
        self.assertEqual(incomplete, [])

    def test_hand_index_holds_every_sequential_task(self):
        self.assertEqual(set(machines.hand_train_machines()), set(machines.hand_train_seq_tasks()))
        self.assertIn("lfsr8_step", machines.hand_train_machines())

    def test_machine_layer_wire_rule(self):
        # A one-input machine whose bit 0 is the input registered at every edge: a proved wire over all reachable
        # states; bit 1 toggles on input 1 (a function of input and state), never a wire.
        nxt = ((0, 1), (2, 3), (0, 1), (2, 3))
        out = (0, 1, 2, 3)
        self.assertEqual(machines.wire_bits(1, nxt, out), {0})
        e = funcdedupe.Design("dev/w", "m", "seq", (("rst", 1), ("x", 1)), (("y", 2),), "", (), frozenset({"y"}),
                              "randfsm", "", "fsm_from_table", (1, 2, nxt, out))
        t = dataclasses.replace(e, name="train/w")
        m_off, _, _, skipped_off = funcdedupe.fsm_layer([e], [t])
        m_on, _, _, skipped_on = funcdedupe.fsm_layer([e], [t], skip_wires=True)
        self.assertEqual((m_off[0]["shared_bits"], m_on[0]["shared_bits"]), (2, 1))
        self.assertEqual(skipped_off, [])
        self.assertEqual(skipped_on, [{"eval": "dev/w", "layer": "fsm", "bits": ["out[0]"], "against_sets": ["train"]}])

    def test_unproved_copies_stay_in_the_comparison(self):
        # One input past the exhaustive limit: the bench draws random words, so a copy of input i0 is not proved.
        n = funcdedupe.EXHAUSTIVE_BITS + 1
        ins = [f"i{k}" for k in range(n)]
        e = synthetic(f"e{n}", ins, "i0")
        t = synthetic(f"t{n}", [f"p{k}" for k in range(n)], "p0")
        with patch.dict(funcdedupe.worker_state, {"skip_wires": True}):
            _, found, _, _, skipped = funcdedupe.compare_one((e, [(0, t)]))
        self.assertEqual(skipped, [])
        self.assertTrue(found and found[0]["bits"], "an unproved copy is compared")


class Coverage(unittest.TestCase):
    """A pair counts as compared only when a layer simulated or tabulated it; the rest are decided by kind or by
    operation, or undecided."""

    def test_hooks_without_a_common_interface_are_not_compared(self):
        # gray and compare both declare COMMON_WIDTH, but one input never matches two inputs at any width.
        gray = built("gray", {"dir": "g2b", "n": 8}, "eval/gray")
        cmp_ = built("compare", {"flags": ["lt", "eq"], "n": 8, "signed": False}, "train/compare")
        pop = built("bitcount", {"count": "ones", "n": 8}, "train/bitcount")
        layers = funcdedupe.run_layers([gray], [cmp_, pop], 1)
        cov = layers["coverage"]
        self.assertEqual(cov["compared"], [["gray", "bitcount", 1]])
        self.assertEqual(cov["decided_by_operation"], [["gray", "compare", "gray_code", "compare", 1]])
        self.assertEqual(cov["undecided"], [])

    def test_same_operation_not_compared_is_undecided(self):
        e = built("hamming", {"code": "7_4", "data_order": "desc", "first_at": "msb", "op": "decode"}, "eval/h74")
        t = built("hamming", {"code": "15_11", "data_order": "desc", "first_at": "msb", "op": "decode"}, "ref/h1511")
        cov = funcdedupe.coverage([e], [t], set())
        self.assertEqual(cov["undecided"], [["hamming", "hamming", "hamming_code", "hamming_code", 1]])
        self.assertEqual(funcdedupe.coverage([e], [t], {(e.name, t.name)})["undecided"], [])


class KnownLeaksAndDrop(unittest.TestCase):
    """The known-leak regression pins all 17 and needs a behavioural catch for each; --drop stages and verifies before
    replacing anything."""

    MANIFEST = ROOT / "items" / "retired-0b63d4ba" / "eval-seed2.manifest.jsonl"

    def setUp(self):
        # The drop journal lives beside funcdedupe.py; tests use their own.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        journal = patch.object(funcdedupe, "DROP_JOURNAL", Path(tmp.name) / ".funcdedupe-drop.json")
        journal.start()
        self.addCleanup(journal.stop)

    def finish_drop(self) -> SystemExit:
        """funcdedupe.py --finish-drop in this process (so the patched journal applies); the SystemExit it ends with."""
        argv = ["funcdedupe.py", "--finish-drop", "--report", str(funcdedupe.DROP_JOURNAL.parent / "r.json")]
        with patch.object(sys, "argv", argv), self.assertRaises(SystemExit) as stop, \
                contextlib.redirect_stderr(io.StringIO()):
            funcdedupe.main()
        return stop.exception

    def test_pinned_leaks_are_the_manifest_index_rows(self):
        rows = [json.loads(line) for line in self.MANIFEST.read_text().splitlines()[1:]]
        index_rows = {r["id"] for r in rows if r["family"] == "zerocount" and r["params"]["mode"] in
                      ("msb_index", "lsb_index")}
        self.assertEqual(sorted(funcdedupe.KNOWN_LEAKS), sorted(index_rows))
        self.assertEqual(len(funcdedupe.KNOWN_LEAKS), 17)

    def test_every_known_leak_caught_by_simulation(self):
        out = funcdedupe.known_leaks(self.MANIFEST, 2)
        self.assertEqual((out["total"], out["missed"]), (17, []))
        self.assertEqual(len(out["train_items"]), 28, "every training-region priority encoder")

    def test_operation_tag_alone_does_not_pass(self):
        def operation_only(evals, train, workers):
            return {"operation": [{"eval": e.name} for e in evals], "same_shape": [], "common_width": [], "fsm": []}
        with patch.object(funcdedupe, "run_layers", side_effect=operation_only):
            out = funcdedupe.known_leaks(self.MANIFEST, 1)
        self.assertEqual(len(out["missed"]), 17)

    def make_set(self, tmp: str, split: str, name: str = "") -> tuple[Path, list]:
        folder = generated_set(Path(tmp) / (name or f"set-{split}"), split, [("gray", {"dir": "b2g", "n": 4}),
                                                                    ("gray", {"dir": "g2b", "n": 5})])
        return folder, [json.loads(line)["id"] for line in (folder / "manifest.jsonl").read_text().splitlines()[1:]]

    def test_drop_stages_verifies_and_keeps_the_survivors(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, ids = self.make_set(tmp, "dev")
            name = load_taskset(str(folder)).name
            funcdedupe.drop_items([str(folder)], {f"{name}/{ids[0]}": "test"}, 1, False)
            after = load_taskset(str(folder))
            self.assertEqual(after.ids, [ids[1]])
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["set-dev"], "no staging left behind")

    def test_drop_refusals_change_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            dev, ids = self.make_set(tmp, "dev")
            official, oids = self.make_set(tmp, "eval")
            train = generated_set(Path(tmp) / "train", "train", [("bitcount", {"n": 4, "count": "ones"})])
            dev_name, off_name = load_taskset(str(dev)).name, load_taskset(str(official)).name
            before = {p: sorted(q.name for q in p.iterdir()) for p in (dev, official, train)}
            cases = {
                "survivors": ([str(dev)], {f"{dev_name}/{ids[0]}": "x"}, 2, False),
                "official": ([str(official)], {f"{off_name}/{oids[0]}": "x"}, 1, False),
                "hand": (["hand-heldout"], {"hand-heldout/abs_diff8": "x"}, 1, True),
                "train role": ([str(train)], {f"{load_taskset(str(train)).name}/x": "x"}, 0, True),
                "unknown item": ([str(dev)], {f"{dev_name}/{ids[0]}": "x", "elsewhere/abc": "x"}, 1, False),
            }
            for label, args in cases.items():
                with self.subTest(label), self.assertRaises(SystemExit):
                    funcdedupe.drop_items(*args)
            self.assertEqual({p: sorted(q.name for q in p.iterdir()) for p in (dev, official, train)}, before)

    def test_a_stale_stage_without_a_journal_is_cleared(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, ids = self.make_set(tmp, "dev")
            stale = Path(tmp) / f".{first.name}.staging"
            stale.mkdir()  # an interruption before any journal: no set was changed
            funcdedupe.drop_items([str(first)], {f"{load_taskset(str(first)).name}/{ids[0]}": "x"}, 1, False)
            self.assertEqual(load_taskset(str(first)).ids, [ids[1]])
            self.assertFalse(stale.exists())

    def test_interrupted_drop_keeps_every_path_and_finishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, ids = self.make_set(tmp, "dev")
            second, ids2 = self.make_set(tmp, "dev", "second")
            gone = {f"{load_taskset(str(first)).name}/{ids[0]}": "x", f"{load_taskset(str(second)).name}/{ids2[0]}": "x"}
            real_rmtree = funcdedupe.shutil.rmtree
            calls = []

            def dies_on_first_item_removal(path, *a, **k):
                if Path(path).resolve().parent in (first.resolve(), second.resolve()):
                    calls.append(path)
                    raise KeyboardInterrupt
                return real_rmtree(path, *a, **k)
            with patch.object(funcdedupe.shutil, "rmtree", side_effect=dies_on_first_item_removal), \
                    self.assertRaises(KeyboardInterrupt):
                funcdedupe.drop_items([str(first), str(second)], gone, 1, False)
            self.assertEqual(len(calls), 1)
            # Interrupted inside the first set: both folders are still there, the first refuses to load (its new
            # manifest no longer lists the item still on disk), and the one journal names both sets.
            self.assertTrue(first.is_dir() and second.is_dir())
            with self.assertRaises(ValueError):
                load_taskset(str(first))
            self.assertEqual(load_taskset(str(second)).ids, ids2, "the second set is untouched")
            journal = funcdedupe.DROP_JOURNAL
            self.assertEqual(json.loads(journal.read_text())["count"], 2)
            with self.assertRaisesRegex(SystemExit, "did not finish"):
                funcdedupe.drop_items([str(first)], {}, 1, False)
            self.assertEqual(self.finish_drop().code, 0)
            self.assertEqual((load_taskset(str(first)).ids, load_taskset(str(second)).ids), ([ids[1]], [ids2[1]]))
            self.assertFalse(journal.exists())

    def test_an_incomplete_journal_is_never_finished(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, ids = self.make_set(tmp, "dev")
            second, ids2 = self.make_set(tmp, "dev", "second")
            journal = funcdedupe.DROP_JOURNAL
            entry = {"folder": str(first), "gone": [ids[0]], "kept": 1, "manifest": "", "rejected": ""}
            for label, text in (("a prefix", json.dumps({"sets": [entry], "count": 2,
                                                          "sha256": funcdedupe.entries_sha256([entry])})),
                                ("a bad checksum", json.dumps({"sets": [entry], "count": 1, "sha256": "0" * 64})),
                                ("torn", '{"sets": [')):
                with self.subTest(label):
                    journal.write_text(text)
                    self.assertIn("not a complete drop journal", str(self.finish_drop().code))
                    self.assertEqual((load_taskset(str(first)).ids, load_taskset(str(second)).ids), (ids, ids2))

    def test_stale_scratch_is_cleared_at_the_start(self):
        # A run killed outright leaves its scratch folder; the next run removes those whose process is gone.
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp):
            gone = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True,
                                  text=True).stdout.strip()
            dead, live = Path(tmp) / f"fd-run-{gone}-x", Path(tmp) / f"fd-run-{os.getpid()}-y"
            for d in (dead, live):
                (d / "fd-bench").mkdir(parents=True)
            funcdedupe.clear_stale_scratch()
            self.assertEqual((dead.exists(), live.exists()), (False, True))
        # A stage an interrupted --drop left on any given set is removed by the next --drop, even one with no drops.
        with tempfile.TemporaryDirectory() as tmp:
            first, ids = self.make_set(tmp, "dev")
            second, _ = self.make_set(tmp, "dev", "second")
            stale = Path(tmp) / f".{second.name}.staging"
            stale.mkdir()
            funcdedupe.drop_items([str(first), str(second)], {f"{load_taskset(str(first)).name}/{ids[0]}": "x"}, 1,
                                  False)
            self.assertFalse(stale.exists())

    def test_the_journal_is_the_commands_own(self):
        self.assertEqual(funcdedupe.DROP_JOURNAL.name, ".funcdedupe-drop.json")
        with tempfile.TemporaryDirectory() as tmp:
            # Two sets in different folders: one journal at the command's path, not beside either set.
            first, ids = self.make_set(str(Path(tmp) / "a"), "dev")
            second, ids2 = self.make_set(str(Path(tmp) / "b"), "dev", "second")
            funcdedupe.DROP_JOURNAL.write_text("{}")
            with self.assertRaisesRegex(SystemExit, "did not finish"):
                funcdedupe.drop_items([str(second)], {}, 1, False)
            funcdedupe.DROP_JOURNAL.unlink()
            gone = {f"{load_taskset(str(first)).name}/{ids[0]}": "x", f"{load_taskset(str(second)).name}/{ids2[0]}": "x"}
            funcdedupe.drop_items([str(first), str(second)], gone, 1, False)
            self.assertFalse(funcdedupe.DROP_JOURNAL.exists())
            self.assertFalse(any(p.name.endswith("drop.json") for p in Path(tmp).rglob("*")))

    def test_set_on_the_wrong_side_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            dev, _ = self.make_set(tmp, "dev")
            for args, side in ((["--train", str(dev), "--eval", "hand-heldout"], "--train"),
                               (["--train", "hand-train", "--eval", "hand-train"], "--eval")):
                with self.subTest(side):
                    r = subprocess.run([sys.executable, "funcdedupe.py", *args, "--report", str(Path(tmp) / "r.json")],
                                       cwd=ROOT, capture_output=True, text=True)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn(f"cannot be given as {side}", r.stderr)


if __name__ == "__main__":
    unittest.main()
