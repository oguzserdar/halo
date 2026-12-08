"""General check: the graders accept right answers and reject wrong ones, the gate refuses inputs it cannot compare
and decides as documented (simulated unchanged and 4-point-worse models at the real sizes), and `run` persists
answers as they return, resumes, and scores a stub server end to end. Offline; IFEval's grader needs lm-eval."""

import contextlib
import importlib.util
import io
import json
import os
import random
import socket
import sys
import tempfile
import threading
import unittest
import unittest.mock
from argparse import Namespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval import general_check as g  # noqa: E402
from eval import general_graders as gr  # noqa: E402
import isolation  # noqa: E402
from eval import paid_requests, runlog  # noqa: E402

TRIANGLE = [{"calculate_triangle_area": {"base": [10], "height": [5], "unit": ["units", ""]}}]
# The possible answers of the selected items multiple_8 and multiple_9, copied from BFCL v3 at the pinned revision
# 61fc0608 (possible_answer/BFCL_v3_multiple.json).
MULTIPLE_8 = [{"realestate.find_properties": {"location": ["SD", "San Diego", "San Diego, CA", "CA"],
                                              "propertyType": ["villa"], "bedrooms": [3],
                                              "budget": [{"min": [300000], "max": [400000]}]}}]
MULTIPLE_9 = [{"calculate_average": {"gradeDict": [{"math": [90], "science": [75], "history": [82], "music": [89]}]}}]
LOG_DIR = tempfile.TemporaryDirectory()


def setUpModule():
    os.environ["HALO_RUNS_LOG"] = str(Path(LOG_DIR.name) / "RUNS.jsonl")


def tearDownModule():
    LOG_DIR.cleanup()


class Graders(unittest.TestCase):
    def test_mmlupro(self):
        for text, gold, want in (
            ("blah. The answer is (C)", "C", 1),
            ("The answer is (B). No wait, the answer is D", "D", 1),
            ("Answer is (A).", "A", 1),
            ("So the answer is **(B)**", "B", 1),
            ("The answer is: **D**", "D", 1),
            ("The answer is (B)", "C", 0),
            ("C", "C", 0),
            ("<think>the answer is (C)</think>The answer is (A)", "C", 0),
            ("The answer is Absolutely unknown", "A", 0),
            ("The answer is I think C", "I", 0),
        ):
            with self.subTest(text=text):
                self.assertEqual(gr.score_mmlupro(text, gold), want)
        self.assertIsNone(gr.parse_mmlupro("The answer is Absolutely unknown"))

    def test_gsm8k(self):
        for text, want in (
            ("The final answer is $18", 1),
            ("The final answer is 18.", 1),
            ("The final answer is **18**", 1),
            ("The final answer is \\boxed{18}.", 1),
            ("Thus \\boxed{18}", 1),
            ("The final answer is 18 dollars", 1),
            ("The final answer is 17", 0),
            ("18", 0),
            ("The final answer is 18e3", 0),
            ("The final answer is 18/3", 0),
            ("The final answer is 18.5", 0),
            ("The final answer is 18 \\boxed{17}", 0),
        ):
            with self.subTest(text=text):
                self.assertEqual(gr.score_gsm8k(text, "18"), want)
        self.assertEqual(gr.score_gsm8k("The final answer is 1,234.", "1234"), 1)
        self.assertIsNone(gr.parse_gsm8k("The final answer is 12e3"))
        self.assertIsNone(gr.parse_gsm8k("The final answer is 12/3"))

    def test_bfcl(self):
        for text, want in (
            ("[calculate_triangle_area(base=10, height=5)]", 1),
            ("calculate_triangle_area(base=10, height=5, unit='Units')", 1),
            ("```python\n[calculate_triangle_area(base=10.0, height=5)]\n```", 1),
            ("[calculate_triangle_area(base=10)]", 0),
            ("[calculate_triangle_area(base=10, height=6)]", 0),
            ("[calculate_triangle_area(base=10, height=5, color='red')]", 0),
            ("[calculate_triangle_area(10, 5)]", 0),
            ("[area(base=10, height=5)]", 0),
            ("[calculate_triangle_area(base=10, height=5), f(x=1)]", 0),
            ("I would call the area function.", 0),
            ("[calculate_triangle_area(base=10, height=5, height=5)]", 0),
            ("[calculate_triangle_area(base=10, height=6, height=5)]", 0),
            ("[calculate_triangle_area(**{'base': 10, 'height': 5})]", 0),
        ):
            with self.subTest(text=text):
                self.assertEqual(gr.score_bfcl(text, TRIANGLE), want)
        self.assertEqual(gr.score_bfcl("[math.hypot(x=4, y=5)]", [{"math.hypot": {"x": [4], "y": [5], "z": ["", 0]}}]),
                         1)

    def test_bfcl_nested_dicts_of_the_selected_items(self):
        good8 = ("[realestate.find_properties(location='San Diego, CA', propertyType='villa', bedrooms=3, "
                 "budget={'min': 300000, 'max': 400000})]")
        self.assertEqual(gr.score_bfcl(good8, MULTIPLE_8), 1)
        self.assertEqual(gr.score_bfcl(good8.replace("400000", "450000"), MULTIPLE_8), 0)
        self.assertEqual(gr.score_bfcl(good8.replace("'max': 400000", "'max': 400000, 'cap': 1"), MULTIPLE_8), 0)
        self.assertEqual(gr.score_bfcl(good8.replace(", 'max': 400000", ""), MULTIPLE_8), 0)
        good9 = "[calculate_average(gradeDict={'math': 90, 'science': 75, 'history': 82, 'music': 89})]"
        self.assertEqual(gr.score_bfcl(good9, MULTIPLE_9), 1)
        self.assertEqual(gr.score_bfcl(good9.replace("89", "88"), MULTIPLE_9), 0)
        self.assertIsNone(gr.parse_bfcl("[calculate_average(gradeDict={}, gradeDict={})]"))

    @unittest.skipUnless(importlib.util.find_spec("lm_eval"), "lm-eval not installed")
    def test_ifeval(self):
        gold = {"key": 1, "prompt": "p", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]}
        rows = [{"id": "a", "answer": "no commas here"}, {"id": "b", "answer": "one, two"}]
        self.assertEqual(g._grade_ifeval(rows, {"a": gold, "b": gold}), {"a": 1, "b": 0})

    @unittest.skipIf(importlib.util.find_spec("lm_eval"), "lm-eval installed")
    def test_missing_ifeval_grader_stops_instead_of_scoring_zero(self):
        gold = {"key": 1, "prompt": "p", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]}
        with self.assertRaisesRegex(SystemExit, "IFEval grader failed"):
            g._grade_ifeval([{"id": "a", "answer": "x"}], {"a": gold})


# ---------------------------------------------------------------- gate inputs
STRATA = {"bfcl": ["simple", "multiple"], "gsm8k": ["all"], "ifeval": ["all"], "mmlupro": ["law", "math"]}


def make_items(folder: Path, per_stratum: int = 10) -> list[dict]:
    items = [
        {"area": area, "id": f"{area}/{s}/{i}", "stratum": s, "prompt": f"Q {area} {s} {i}", "gold": "1"}
        for area, strata in STRATA.items()
        for s in strata
        for i in range(per_stratum)
    ]
    write_items(folder, items)
    return items


def write_items(folder: Path, items: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "items.jsonl").write_text("".join(json.dumps(it) + "\n" for it in items))
    (folder / "selection.json").write_text(json.dumps({"selection_digest": g.selection_digest(items)}))


def accept_as_committed(case: unittest.TestCase, items: list[dict]) -> None:
    """For the rest of ``case``: a selection file counts as committed and ``items`` hold the check's populations."""
    sizes = {}
    for it in items:
        sizes[g.size_key(it)] = sizes.get(g.size_key(it), 0) + 1
    for mock in (unittest.mock.patch.object(g, "committed_clean", lambda path: True),
                 unittest.mock.patch.object(g, "SIZES", sizes)):
        mock.start()
        case.addCleanup(mock.stop)


def settings_for(run: str, revision: str, digest: str) -> dict:
    temperature, seed = g.RUNS[run]
    return {"model": "served", "model_revision": revision, "run": run, "temperature": temperature, "seed": seed,
            "seed_derivation": g.SEED_DERIVATION, "top_p": 1.0 if temperature == 0 else 0.95, **g.NEUTRAL,
            "max_tokens": 4096, "chat_template_kwargs": {"enable_thinking": False}, "selection_digest": digest}


def write_scored(folder: Path, items: list[dict], scores: dict[str, dict[str, int]], revision: str) -> None:
    """A scored run per run name: scores[run][id]."""
    folder.mkdir(parents=True, exist_ok=True)
    digest = g.selection_digest(items)
    for run in g.RUNS:
        result = {"settings": settings_for(run, revision, digest), "selection_digest": digest,
                  "scorer_digest": g.scorer_digest()}
        (folder / f"{run}.json").write_text(json.dumps(result))
        rows = [{"id": it["id"], "area": it["area"], "score": scores[run][it["id"]]} for it in items]
        (folder / f"{run}.scores.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def edit_run(folder: Path, run: str, rows=None, result=None):
    if rows is not None:
        path = folder / f"{run}.scores.jsonl"
        lines = [json.loads(x) for x in path.read_text().splitlines()]
        path.write_text("".join(json.dumps(r) + "\n" for r in rows(lines)))
    if result is not None:
        path = folder / f"{run}.json"
        data = json.loads(path.read_text())
        result(data)
        path.write_text(json.dumps(data))


class GateInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.items = make_items(self.tmp / "items")
        ones = {run: {it["id"]: 1 for it in self.items} for run in g.RUNS}
        write_scored(self.tmp / "base", self.items, ones, "hub@abc")
        write_scored(self.tmp / "tuned", self.items, ones, "ckpt-16")
        self.selection = self.tmp / "committed.json"  # what eval/general_selection.json holds once regenerated
        self.selection.write_text((self.tmp / "items" / "selection.json").read_text())
        accept_as_committed(self, self.items)

    def gate(self):
        return g.gate(self.tmp / "items", self.tmp / "base", self.tmp / "tuned", self.selection)

    def refused(self, pattern):
        with self.assertRaisesRegex(SystemExit, pattern):
            self.gate()

    def test_valid_inputs_pass(self):
        verdict = self.gate()
        self.assertTrue(verdict["pass"])
        self.assertEqual(sorted(verdict["areas"]), sorted(g.AREAS))
        self.assertEqual(sorted(verdict["areas"]["bfcl"]["strata"]), ["multiple", "simple"])

    def test_items_other_than_the_committed_selection_refused(self):
        small = [it for it in self.items if it["id"].endswith("/0")]  # every area and stratum, one item each
        write_items(self.tmp / "items", small)
        ones = {run: {it["id"]: 1 for it in small} for run in g.RUNS}
        write_scored(self.tmp / "base", small, ones, "hub@abc")
        write_scored(self.tmp / "tuned", small, ones, "ckpt-16")
        self.refused("not the committed selection")

    def test_stale_committed_selection_refused(self):
        # the committed manifest from before the digest was recorded (sizes 200/300/300/100/100) holds no digest
        self.selection.write_text(json.dumps({"sizes": {"gsm8k": 300}, "items": []}))
        self.refused("is stale")

    def test_empty_inputs_refused(self):
        for run in g.RUNS:
            for side in ("base", "tuned"):
                edit_run(self.tmp / side, run, rows=lambda rows: [])
        self.refused("have no score")

    def test_empty_selection_refused(self):
        write_items(self.tmp / "items", [])
        self.refused("empty")

    def test_jointly_missing_ids_refused(self):
        for side in ("base", "tuned"):
            edit_run(self.tmp / side, "s1", rows=lambda rows: rows[1:])
        self.refused("have no score")

    def test_missing_area_refused(self):
        for side in ("base", "tuned"):
            edit_run(self.tmp / side, "greedy", rows=lambda rows: [r for r in rows if r["area"] != "gsm8k"])
        self.refused("have no score")
        write_items(self.tmp / "items", [it for it in self.items if it["area"] != "gsm8k"])
        self.refused("no items for")

    def test_item_without_stratum_refused(self):
        items = [dict(it) for it in self.items]
        del items[0]["stratum"]
        (self.tmp / "items" / "items.jsonl").write_text("".join(json.dumps(it) + "\n" for it in items))
        self.refused("stratum")

    def test_extra_id_refused(self):
        edit_run(self.tmp / "tuned", "s2", rows=lambda rows: [*rows, {"id": "bfcl/x", "area": "bfcl", "score": 1}])
        self.refused("not in the selection")

    def test_duplicate_id_refused(self):
        edit_run(self.tmp / "base", "greedy", rows=lambda rows: [*rows, rows[0]])
        self.refused("appears twice")

    def test_wrong_area_refused(self):
        edit_run(self.tmp / "base", "greedy", rows=lambda rows: [{**rows[0], "area": "gsm8k"}, *rows[1:]])
        self.refused("another area")

    def test_non_binary_scores_refused(self):
        for bad in (2, 0.5, True, None, "1"):
            with self.subTest(score=bad):
                self.setUp()
                edit_run(self.tmp / "tuned", "s1", rows=lambda rows, bad=bad: [{**rows[0], "score": bad}, *rows[1:]])
                self.refused("non-binary")

    def test_missing_run_refused(self):
        (self.tmp / "tuned" / "s2.json").unlink()
        self.refused("no scored s2 run")

    def test_missing_setting_refused(self):
        for key in ("top_k", "model_revision", "chat_template_kwargs"):
            with self.subTest(key=key):
                self.setUp()
                for side in ("base", "tuned"):
                    edit_run(self.tmp / side, "s1", result=lambda d, key=key: d["settings"].pop(key))
                self.refused("settings lack")

    def test_settings_differing_refused(self):
        edit_run(self.tmp / "tuned", "s1", result=lambda d: d["settings"].update(max_tokens=2048))
        self.refused("differ in \\['max_tokens'\\]")

    def test_run_labels_checked(self):
        edit_run(self.tmp / "base", "s1", result=lambda d: d["settings"].update(seed=5))
        self.refused("not those of run s1")

    def test_mixed_checkpoints_refused(self):
        edit_run(self.tmp / "tuned", "s2", result=lambda d: d["settings"].update(model_revision="ckpt-12"))
        self.refused("different models or revisions")

    def test_same_revision_on_both_sides_refused(self):
        for run in g.RUNS:
            edit_run(self.tmp / "tuned", run, result=lambda d: d["settings"].update(model_revision="hub@abc"))
        self.refused("same revision")

    def test_other_graders_refused(self):
        edit_run(self.tmp / "tuned", "greedy", result=lambda d: d.update(scorer_digest="0" * 64))
        self.refused("scorer digest")

    def test_other_items_refused(self):
        items = [dict(it) for it in self.items]
        items[0]["gold"] = "2"
        write_items(self.tmp / "items", items)
        self.refused("not the committed selection")
        self.selection.write_text((self.tmp / "items" / "selection.json").read_text())
        self.refused("selection digest")  # the runs were scored on the old items
        (self.tmp / "items" / "selection.json").write_text(json.dumps({"selection_digest": "x"}))
        self.refused("does not match selection.json")


# ---------------------------------------------------------------- gate decision
REAL = {"ifeval": (0.75, 541), "mmlupro": (0.65, 1500), "gsm8k": (0.93, 1319), "bfcl": (0.80, 600)}


def simulate(accuracy: float, n: int, drop: float, rng: random.Random) -> tuple[dict, dict]:
    """Per-run 0/1 scores for a base and a candidate `drop` worse (0.04 = 4 points). Item accuracies spread as
    Beta(concentration 0.5); sampled runs are independent draws; an unchanged candidate's greedy answers equal the
    base's (greedy decoding of the same weights)."""
    conc = 0.5
    p = [rng.betavariate(accuracy * conc, (1 - accuracy) * conc) for _ in range(n)]
    q = [x * (1 - drop / accuracy) for x in p]
    base = {r: {str(i): int(rng.random() < p[i]) for i in range(n)} for r in g.RUNS}
    tuned = {r: {str(i): int(rng.random() < q[i]) for i in range(n)} for r in g.RUNS}
    if drop == 0:
        tuned["greedy"] = dict(base["greedy"])
    return base, tuned


class GateDecision(unittest.TestCase):
    TRIALS = 100

    def pass_rate(self, area, drop):
        accuracy, n = REAL[area]
        ids = [str(i) for i in range(n)]
        passed = 0
        for trial in range(self.TRIALS):
            base, tuned = simulate(accuracy, n, drop, random.Random(f"{area}:{drop}:{trial}"))
            verdict = g.decide(ids, dict.fromkeys(ids, "all"), base, tuned)
            low, high = verdict["drop_95"]
            self.assertLessEqual(low, verdict["drop"])
            self.assertGreaterEqual(high, verdict["drop"])
            passed += verdict["pass"]
        return passed / self.TRIALS

    def test_unchanged_passes_and_four_point_drop_fails(self):
        """At the real sizes: an unchanged model passes each area in at least 97 of 100 simulated checks, a model
        4 points worse in at most 4 (the analytic rates are in the module docstring of eval/general_check.py)."""
        for area in REAL:
            with self.subTest(area=area):
                self.assertGreaterEqual(self.pass_rate(area, 0.0), 0.97)
                self.assertLessEqual(self.pass_rate(area, 0.04), 0.04)

    def test_threshold_and_discordant_pairs(self):
        ids = [str(i) for i in range(100)]
        base = {r: dict.fromkeys(ids, 1) for r in g.RUNS}
        tuned = {r: {i: int(int(i) >= 2) for i in ids} for r in g.RUNS}  # 2 points lower in every run
        verdict = g.decide(ids, dict.fromkeys(ids, "all"), base, tuned)
        self.assertEqual(verdict["drop"], 2.0)
        self.assertTrue(verdict["pass"])
        self.assertEqual(verdict["runs"]["s1"]["right_only_base"], 2)
        self.assertEqual(verdict["runs"]["s1"]["right_only_tuned"], 0)
        tuned["s2"]["50"] = 0  # 2.33 points over the three runs
        self.assertFalse(g.decide(ids, dict.fromkeys(ids, "all"), base, tuned)["pass"])

    def test_one_bad_run_is_averaged_not_decisive(self):
        ids = [str(i) for i in range(100)]
        base = {r: dict.fromkeys(ids, 1) for r in g.RUNS}
        tuned = {r: dict.fromkeys(ids, 1) for r in g.RUNS}
        tuned["s2"] = {i: int(int(i) >= 5) for i in ids}  # 5 points lower in one run: 1.67 over three
        self.assertTrue(g.decide(ids, dict.fromkeys(ids, "all"), base, tuned)["pass"])

    def test_gate_from_files_reports_and_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            items = make_items(Path(tmp, "items"), per_stratum=50)
            base = {r: {it["id"]: 1 for it in items} for r in g.RUNS}
            tuned = {r: {it["id"]: int(not (it["area"] == "gsm8k" and it["id"].endswith("/3"))) for it in items}
                     for r in g.RUNS}
            write_scored(Path(tmp, "base"), items, base, "hub@abc")
            write_scored(Path(tmp, "tuned"), items, tuned, "ckpt-16")
            accept_as_committed(self, items)
            log = Path(os.environ["HALO_RUNS_LOG"])
            before = log.read_text().splitlines() if log.exists() else []
            with contextlib.redirect_stdout(io.StringIO()):
                status = g.main(
                    ["gate", "--items", f"{tmp}/items", "--base", f"{tmp}/base", "--tuned", f"{tmp}/tuned",
                     "--selection", f"{tmp}/items/selection.json"]
                )
            self.assertEqual(status, 0)
            lines = log.read_text().splitlines()
            self.assertEqual(len(lines), len(before) + 1 + (not before))
            self.assertIn("header", json.loads(lines[0]))
            entry = json.loads(lines[-1])
            self.assertEqual(entry["used_for"], "gate")
            self.assertEqual(entry["headline"]["gsm8k"], 2.0)
            self.assertEqual(entry["model_revision"], ["hub@abc", "ckpt-16"])
            self.assertEqual(entry["max_tokens"], 4096)


# ---------------------------------------------------------------- run against a stub server
class Stub(BaseHTTPRequestHandler):
    ANSWERS = {
        "Q-mmlu": "The answer is (B)",
        "Q-gsm": "The final answer is 7",
        "Q-bfcl": "[calculate_triangle_area(base=10, height=5)]",
        "Q-wrong": "The final answer is 7/2",
        "Q-ifeval": "a long answer",
    }

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = body["messages"][0]["content"]
        self.server.payloads.append(body)
        if self.server.fail_once.get(prompt):
            self.server.fail_once[prompt] -= 1
            self.send_response(500)
            self.end_headers()
            return
        text = next(v for k, v in self.ANSWERS.items() if k in prompt)
        finish = "length" if "Q-ifeval" in prompt else "stop"
        out = json.dumps({"choices": [{"message": {"role": "assistant", "content": text},
                                       "finish_reason": finish}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class EndToEnd(unittest.TestCase):
    ITEMS = [
        {"area": "mmlupro", "id": "m1", "stratum": "math", "prompt": "Q-mmlu", "gold": "B"},
        {"area": "gsm8k", "id": "g1", "stratum": "all", "prompt": "Q-gsm", "gold": "7"},
        {"area": "gsm8k", "id": "g2", "stratum": "all", "prompt": "Q-wrong", "gold": "7"},
        {"area": "bfcl", "id": "b1", "stratum": "simple", "prompt": "Q-bfcl", "gold": TRIANGLE},
        {"area": "ifeval", "id": "i1", "stratum": "all", "prompt": "Q-ifeval", "gold": {}},
    ]

    def setUp(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.server = ThreadingHTTPServer(("127.0.0.1", port), Stub)
        self.server.payloads, self.server.fail_once = [], {}
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        write_items(self.folder, self.ITEMS)
        self.committed = self.folder / "committed.json"  # what eval/general_selection.json holds once regenerated
        self.committed.write_text((self.folder / "selection.json").read_text())
        self.args = Namespace(items=self.folder, model="stub", model_revision="stub@1", run="s1",
                              out=self.folder / "out", base_url=f"http://127.0.0.1:{port}", max_tokens=64,
                              chat_template_kwargs='{"enable_thinking": false}', concurrency=4, timeout=10,
                              answers_only=True, max_requests=len(self.ITEMS), max_errors=3,
                              selection=self.committed, isolation_report=self.folder / "report.json",
                              check_only=False)
        mock = unittest.mock.patch.object(isolation, "verify_report", lambda report, taskset: None)
        mock.start()
        self.addCleanup(mock.stop)
        accept_as_committed(self, self.ITEMS)

    def test_a_selection_that_is_not_committed_or_not_the_full_population_is_refused(self):
        with unittest.mock.patch.object(g, "committed_clean", lambda path: False), \
                self.assertRaisesRegex(SystemExit, "not committed"):
            g.run(self.args)
        with unittest.mock.patch.object(g, "SIZES", {**g.SIZES, "gsm8k": 1319}), \
                self.assertRaisesRegex(SystemExit, "not the check's populations"):
            g.run(self.args)
        self.assertEqual(self.server.payloads, [])

    def test_resume_refuses_answers_that_are_not_this_selections(self):
        self.args.max_requests = len(self.ITEMS)
        self.assertIsNone(g.run(self.args))
        path = self.args.out / "s1.answers.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        path.write_text("".join(json.dumps(r) + "\n" for r in rows[:-1] + [{**rows[-1], "id": "zz"}]))
        sent = len(self.server.payloads)
        with self.assertRaisesRegex(SystemExit, "not one answer of an item"):
            g.run(self.args)
        self.assertEqual(len(self.server.payloads), sent)

    def test_run_persists_resumes_and_scores(self):
        self.server.fail_once = {"Q-gsm": 1}  # one request fails, and is sent once
        with self.assertRaisesRegex(SystemExit, "1 of 5 requests failed"):
            g.run(self.args)
        self.assertEqual(len(self.server.payloads), 5)
        saved = (self.args.out / "s1.answers.jsonl").read_text().splitlines()
        self.assertEqual(len(saved), 4)
        with self.assertRaisesRegex(SystemExit, "finish the run"):
            g.score(self.folder, self.args.out, "s1")
        paid = (self.args.out / "s1.answers.jsonl").read_bytes()
        self.assertIsNone(g.run(self.args))  # resumes: only the failed item is requested again
        self.assertEqual(len(self.server.payloads), 6)
        self.assertTrue((self.args.out / "s1.answers.jsonl").read_bytes().startswith(paid),
                        "answers already paid for are kept as they were")
        self.assertEqual(len((self.args.out / "s1.answers.jsonl").read_text().splitlines()), 5)
        payload = self.server.payloads[-1]
        self.assertEqual((payload["top_k"], payload["min_p"], payload["repetition_penalty"]), (-1, 0.0, 1.0))
        self.assertEqual(payload["seed"], g.request_seed(1, "g1", 0))
        result = g.score(self.folder, self.args.out, "s1")
        self.assertEqual(result["scores"], {"bfcl": 100.0, "gsm8k": 50.0, "ifeval": 0.0, "mmlupro": 100.0})
        self.assertEqual(result["unparsed"]["gsm8k"], 1)
        self.assertEqual(result["truncated"]["ifeval"], 1)
        self.assertEqual((result["truncation_rate"]["ifeval"], result["truncation_rate"]["gsm8k"]), (100.0, 0.0))
        self.assertEqual(result["truncation_flag"], ["ifeval"])
        self.assertEqual(result["scorer_digest"], g.scorer_digest())

    def test_resume_with_other_settings_refused(self):
        self.assertIsNone(g.run(self.args))
        self.args.model_revision = "stub@2"
        with self.assertRaisesRegex(SystemExit, "other settings"):
            g.run(self.args)

    def test_run_refuses_items_that_do_not_match_their_selection(self):
        (self.folder / "items.jsonl").write_text(
            "".join(json.dumps({**it, "gold": "9"}) + "\n" for it in self.ITEMS)
        )
        with self.assertRaisesRegex(SystemExit, "does not match selection.json"):
            g.run(self.args)

    def test_a_stale_committed_selection_stops_before_any_request_or_server(self):
        self.committed.write_text(json.dumps({"sizes": g.SIZES}))
        self.args.base_url = None
        with unittest.mock.patch.object(g, "serve", side_effect=AssertionError("a server was launched")), \
                self.assertRaisesRegex(SystemExit, "stale"):
            g.run(self.args)
        self.assertEqual(self.server.payloads, [])

    def test_items_other_than_the_committed_selection_are_not_sampled(self):
        self.committed.write_text(json.dumps({"selection_digest": "0" * 64}))
        with self.assertRaisesRegex(SystemExit, "not the committed selection"):
            g.run(self.args)
        self.assertEqual(self.server.payloads, [])

    def test_a_failing_isolation_report_stops_before_anything_is_written_or_sent(self):
        def refuse(report, taskset):
            raise isolation.IsolationError("active verdict fail")

        self.args.base_url = None
        with unittest.mock.patch.object(isolation, "verify_report", refuse), \
                unittest.mock.patch.object(g, "serve", side_effect=AssertionError("a server was launched")), \
                self.assertRaisesRegex(SystemExit, "no passing isolation report"):
            g.run(self.args)
        self.assertEqual(self.server.payloads, [])
        self.assertFalse(self.args.out.exists())

    def test_check_only_sends_and_writes_nothing(self):
        self.args.check_only = True
        self.assertIsNone(g.run(self.args))
        self.args.max_requests = len(self.ITEMS) - 1
        with self.assertRaisesRegex(SystemExit, "more than --max-requests"):
            g.run(self.args)
        self.assertEqual(self.server.payloads, [])
        self.assertFalse(self.args.out.exists())

    def test_max_requests_guard(self):
        for limit, pattern in ((None, "--max-requests is required"), (4, "plans 5 requests")):
            with self.subTest(limit=limit):
                self.args.max_requests = limit
                with self.assertRaisesRegex(SystemExit, pattern):
                    g.run(self.args)
                self.assertEqual(self.server.payloads, [])

    def test_interruption_stops_queued_work_and_keeps_returned_answers(self):
        sent = []
        real = paid_requests.post

        def interrupt_second(base_url, payload, timeout):
            sent.append(1)
            if len(sent) == 2:
                raise KeyboardInterrupt
            return real(base_url, payload, timeout)

        self.args.concurrency = 1
        with unittest.mock.patch.object(paid_requests, "post", interrupt_second), \
                self.assertRaises(KeyboardInterrupt):
            g.run(self.args)
        self.assertEqual(len(sent), 2, "queued requests are not sent after the interruption")
        self.assertEqual(len((self.args.out / "s1.answers.jsonl").read_text().splitlines()), 1)

    def test_an_unusable_body_is_kept_raw(self):
        with unittest.mock.patch.object(paid_requests, "post", lambda *args: b"not json"), \
                self.assertRaisesRegex(SystemExit, "of 5 requests failed"):
            g.run(self.args)
        rejects = (self.args.out / "s1.rejects.jsonl").read_text().splitlines()
        self.assertTrue(rejects)
        self.assertEqual({json.loads(r)["raw"] for r in rejects}, {"not json"})
        self.assertEqual((self.args.out / "s1.answers.jsonl").read_text(), "")


class RunLog(unittest.TestCase):
    def test_committed_log_starts_with_its_header(self):
        first = json.loads((ROOT / "eval" / "RUNS.jsonl").read_text().splitlines()[0])
        self.assertEqual(first, runlog.HEADER)
        self.assertIn("No decision", first["header"])

    def test_used_for_is_checked(self):
        with self.assertRaises(SystemExit):
            runlog.append(used_for="training", model="m", model_revision="r", task_set_digest="d", seeds=[1],
                          output=None, headline=None, max_tokens=16384)


if __name__ == "__main__":
    unittest.main()
