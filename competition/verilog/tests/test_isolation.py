"""isolation.py loads every registered set and archived manifest together. Its active verdict fails on each way
training, dev or val could see evaluation; the archives only record historical exposure.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import funcdedupe
import isolation
from tasksets import load_taskset
from test_tasksets import generated_set
from vgen.families import FAMILIES, build_item
from vgen.items import identity, item_rng

ROOT = Path(__file__).resolve().parent.parent
DEBOUNCE = {"k": 3, "reset_value": 0, "reset_low": False, "edge": "none"}


class Isolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.src = Path(tmp.name) / "src"
        generated_set(cls.src / "train", "train", [("bitcount", {"n": 4, "count": "ones"})])
        generated_set(cls.src / "official", "eval", [("gray", {"dir": "b2g", "n": 4}), ("debounce", DEBOUNCE)])
        generated_set(cls.src / "val", "val", [("oneshot", {"k": 3, "retrigger": False, "done": False,
                                                            "reset_low": False})])
        # Gray-to-binary: its bit 0 is the parity of all inputs, bit 0 of the training ones-count, the pinned exception.
        generated_set(cls.src / "dev", "dev", [("gray", {"dir": "g2b", "n": 5})])
        generated_set(cls.src / "zerocount", "dev", [("zerocount", {"n": 8, "mode": "tzc", "flag": True})])
        generated_set(cls.src / "dev-hand", "dev", [("gray", {"dir": "b2g", "n": 6}),
                                                    ("hamming", {"code": "7_4", "data_order": "asc",
                                                                 "first_at": "lsb", "op": "encode"})])
        generated_set(cls.src / "dev-polarity", "dev", [("debounce", {**DEBOUNCE, "reset_low": True})])
        (cls.src / "retired").mkdir()
        shutil.copy(cls.src / "official" / "manifest.jsonl", cls.src / "retired" / "official.manifest.jsonl")
        shutil.copy(cls.src / "zerocount" / "manifest.jsonl", cls.src / "retired" / "zerocount.manifest.jsonl")
        cls.extra = {name: cls.src.parent / name for name in ("zerocount", "dev-hand", "dev-polarity")}
        for name, path in cls.extra.items():
            shutil.move(cls.src / name, path)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.items = Path(tmp.name).resolve() / "items"
        shutil.copytree(self.src, self.items)
        retired = self.items / "retired"
        self.registry = {
            "active": {
                "train": [{"set": str(self.items / "train"), "count": 1, "seed": 1, "exclude": []}],
                "hand-train": [{"set": "hand-train", "count": 16}],
                "official": [{"set": str(self.items / "official"), "count": 2, "seed": 1, "exclude": []}],
                "hand-heldout": [{"set": "hand-heldout", "count": 7}],
                "val": [{"set": str(self.items / "val"), "min": 1, "max": 2, "seed": 1, "exclude": []}],
                "dev": [{"set": str(self.items / "dev"), "count": 1, "seed": 1, "exclude": []}],
            },
            "historical": {"manifests": [str(retired / "official.manifest.jsonl"),
                                         str(retired / "zerocount.manifest.jsonl")],
                           "once_official": [str(retired / "official.manifest.jsonl")],
                           "pinned": {str(m): isolation.file_sha256(m) for m in (retired / "official.manifest.jsonl",
                                                                                 retired / "zerocount.manifest.jsonl")}},
            "text_threshold": 0.5,
            "wire_bits": json.loads((ROOT / "isolation_sets.json").read_text())["wire_bits"],
            "allowed_partial": json.loads((ROOT / "isolation_sets.json").read_text())["allowed_partial"],
        }

    def add_dev(self, name: str, count: int) -> Path:
        shutil.copytree(self.extra[name], self.items / name)
        self.registry["active"]["dev"].append({"set": str(self.items / name), "count": count})
        return self.items / name

    def run_check(self) -> tuple[int, dict]:
        sets = self.items.parent / "sets.json"
        sets.write_text(json.dumps(self.registry))
        report = self.items.parent / "report.json"
        r = subprocess.run([sys.executable, "isolation.py", "--sets", sets, "--items", self.items, "--report", report,
                            "--workers", "1"], cwd=ROOT, capture_output=True, text=True)
        self.assertTrue(report.is_file(), r.stderr)
        return r.returncode, json.loads(report.read_text())

    def kinds(self, report) -> set:
        return {p["kind"] for p in report["problems"]}

    def test_clean_sets_pass_and_archives_are_history(self):
        code, report = self.run_check()
        self.assertEqual((code, report["problems"]), (0, []))
        # The archived official manifest repeats the live official set and the zerocount archive holds a training
        # operation (priority_encode, hand-train priority_encoder8): recorded, never failing.
        self.assertEqual(report["verdict"], {"active": "pass", "historical": "exposure recorded", "archives": "intact"})
        self.assertTrue(report["passed"])
        self.assertEqual(set(report["set_digests"]), {s["name"] for s in report["sets"]})
        allowed = report["allowed_partial_matches"]
        self.assertEqual(allowed["abs_diff8 less-than"]["count"], 0)
        self.assertGreaterEqual(allowed["gray decode parity"]["count"], 1)
        self.assertEqual({m["layer"] for m in allowed["gray decode parity"]["matches"]}, {"common_width"})
        hist = report["historical"]["manifests"]
        self.assertEqual(len(hist[str(self.items / "retired" / "official.manifest.jsonl")]
                             ["identities_in_active_sets"]), 2)
        self.assertEqual(hist[str(self.items / "retired" / "zerocount.manifest.jsonl")]["training_operation"],
                         {"priority_encode": 1})
        self.assertEqual({s["role"] for s in report["sets"]}, set(isolation.ROLES))
        tvh = report["train_vs_held"]
        self.assertEqual(tvh["function"]["layers"]["coverage"]["undecided"], [])
        self.assertEqual(tvh["text"]["summary"]["flagged"], 0)

    def test_wire_rule_is_named_counted_and_can_be_turned_off(self):
        # hand-heldout hamming74_encode.c[6] and hand-train bin_to_thermo4.t[7] both copy input bit 3.
        for bad in (None, True, {**self.registry["wire_bits"], "skip": "yes"}, {**self.registry["wire_bits"], "rule": ""},
                    {**self.registry["wire_bits"], "applies_to": "same_shape"}):
            with self.subTest(bad=bad):
                self.assertTrue(isolation.registry_problems({**self.registry, "wire_bits": bad}))
        code, report = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(report["wire_bits"]["rule"], self.registry["wire_bits"])
        counts = report["wire_bits"]["skipped_bits_by_set_pair"]["train_vs_held"]
        self.assertGreaterEqual(counts["hand-heldout vs hand-train"], 1)
        skipped = [r for r in report["train_vs_held"]["wire_bits"]["skipped_bits"]
                   if r["eval"] == "hand-heldout/hamming74_encode"]
        self.assertTrue(any("c[6]" in r["bits"] and "hand-train" in r["against_sets"] for r in skipped))
        self.registry["wire_bits"] = {**self.registry["wire_bits"], "skip": False}
        code, report = self.run_check()
        self.assertEqual(code, 1)
        hits = {(p["eval"], p["train"]) for p in report["problems"] if p["kind"] == "function"}
        self.assertIn(("hand-heldout/hamming74_encode", "hand-train/bin_to_thermo4"), hits)
        self.assertEqual(report["wire_bits"]["skipped_bits_by_set_pair"]["train_vs_held"], {})

    def test_registry_counts_and_roles_enforced(self):
        active = self.registry["active"]
        cases = {
            "empty val": ("val", []),
            "no hand-heldout": ("hand-heldout", []),
            "hand set elsewhere": ("dev", active["dev"] + [{"set": "hand-heldout", "count": 7}]),
            "no count": ("official", [{"set": active["official"][0]["set"]}]),
        }
        for label, (role, entries) in cases.items():
            with self.subTest(label):
                bad = {**self.registry, "active": {**active, role: entries}}
                self.assertTrue(isolation.registry_problems(bad), label)
        self.assertEqual(isolation.registry_problems(self.registry), [])
        active["official"][0]["count"] = 200
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([(p["kind"], p["items"]) for p in report["problems"]], [("count", 2)])

    def test_unregistered_folder_fails(self):
        shutil.copytree(self.items / "dev", self.items / "dev-extra")
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([p["path"] for p in report["problems"] if p["kind"] == "unregistered"],
                         [str(self.items / "dev-extra")])

    def test_missing_and_incomplete_sets_fail(self):
        self.registry["active"]["val"] = [{"set": str(self.items / "val-absent"), "count": 1}]
        shutil.rmtree(self.items / "val")
        (self.items / "train" / "manifest.jsonl").unlink()
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(self.kinds(report), {"unloadable", "incomplete", "function_skipped"})
        self.assertEqual([p["category"] for p in report["problems"] if p["kind"] == "function_skipped"],
                         ["val_vs_official", "val_vs_hand_heldout"],
                         "with no val set, neither val comparison can run, and each says so")

    def test_shared_identity_and_training_operation_fail(self):
        leak = self.add_dev("zerocount", 1)
        train = self.items / "train"
        row = json.loads((leak / "manifest.jsonl").read_text().splitlines()[1])
        shutil.copytree(leak / row["id"], train / row["id"])
        lines = (train / "manifest.jsonl").read_text().splitlines()
        header = json.loads(lines[0])
        (train / "manifest.jsonl").write_text("\n".join([json.dumps({**header, "kept": 2}), lines[1],
                                                         json.dumps(row)]) + "\n")
        self.registry["active"]["train"][0]["count"] = 2
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([(c["id"], c["roles"]) for c in report["identity"]], [(row["id"], ["dev", "train"])])
        self.assertEqual([(c["operation"], c["held_items"]) for c in report["train_vs_held"]["operation"]],
                         [("priority_encode", [f"{leak}/{row['id']}"])])
        self.assertTrue({"identity", "operation", "function"} <= self.kinds(report), self.kinds(report))

    def test_dev_repeating_hand_heldout_fails(self):
        dev = self.add_dev("dev-hand", 2)
        code, report = self.run_check()
        self.assertEqual(code, 1)
        failing = report["dev_vs_hand_heldout"]["function"]["failing"]
        ids = {"gray": identity("gray", {"dir": "b2g", "n": 6}),
               "hamming": identity("hamming", {"code": "7_4", "data_order": "asc", "first_at": "lsb",
                                               "op": "encode"})}
        self.assertEqual(ids, {"gray": "f36c4ac4d991f52b", "hamming": "74f11ea3b31d00f2"})
        full = {(m["eval"], m["train"]) for m in failing if m["full"]}
        self.assertEqual(full, {("hand-heldout/gray_encode6", f"{dev}/{ids['gray']}"),
                                ("hand-heldout/hamming74_encode", f"{dev}/{ids['hamming']}")})
        self.assertEqual({p["category"] for p in report["problems"] if p["kind"] == "held_function"},
                         {"dev_vs_hand_heldout"})

    def test_dev_repeating_official_up_to_reset_polarity_fails(self):
        dev = self.add_dev("dev-polarity", 1)
        code, report = self.run_check()
        self.assertEqual(code, 1)
        flipped = identity("debounce", {**DEBOUNCE, "reset_low": True})
        self.assertEqual(report["dev_vs_official"]["reset_polarity"],
                         [{"item": f"{dev}/{flipped}", "other": f"{self.items / 'official'}/"
                                                               f"{identity('debounce', DEBOUNCE)}"}])
        self.assertIn("held_reset_polarity", self.kinds(report))
        self.assertEqual(report["dev_vs_official"]["function"]["layers_run"], ["same_shape", "fsm"])

    def test_dev_machine_equal_to_an_official_machine_fails(self):
        # The same 3-state machine with states 1 and 2 numbered the other way round: two identities, one function.
        machine = {"states": 3, "nin": 1, "nout": 1, "next": [[0, 1], [2, 0], [2, 1]], "out": [0, 0, 1],
                   "reset_low": False}
        renumbered = {**machine, "next": [[0, 2], [1, 2], [1, 0]], "out": [0, 1, 0]}
        with tempfile.TemporaryDirectory() as tmp:
            dev = load_taskset(str(generated_set(Path(tmp) / "dev", "dev", [("randfsm", renumbered)])))
            official = load_taskset(str(generated_set(Path(tmp) / "official", "eval", [("randfsm", machine)])))
            section, problems = isolation.held_pair("dev_vs_official", [dev], [official], 1, "full", True)
        self.assertEqual(section["identity"], [])
        self.assertIn(("fsm", True), {(m["layer"], m["full"]) for m in section["function"]["failing"]})
        self.assertEqual({p["kind"] for p in problems}, {"held_function"})

    def test_items_the_generator_refuses_today_fail(self):
        problems = []
        gray_ids = {name: [r["id"] for r in map(json.loads, (self.items / name / "manifest.jsonl").read_text()
                                                 .splitlines()[1:]) if r["family"] == "gray"]
                    for name in ("official", "dev")}
        with patch.object(FAMILIES["gray"], "refusal", side_effect=lambda p: "gray: refused now", create=True):
            isolation.load_active(self.registry, problems)
        self.assertEqual({(p["kind"], p["set"], tuple(p["items"])) for p in problems},
                         {("refused", str(self.items / name), tuple(f"{i}: gray: refused now" for i in ids))
                          for name, ids in gray_ids.items()})
        problems = []
        isolation.load_active(self.registry, problems)
        self.assertEqual(problems, [])

    def test_one_set_per_role_and_a_fresh_registry_verifies_on_its_own(self):
        second = {**self.registry, "active": {**self.registry["active"], "official": self.registry["active"]["official"]
                                              + [{"set": str(self.items / "dev"), "count": 1, "seed": 1,
                                                  "exclude": []}]}}
        self.assertIn("each role holds exactly one", " ".join(p["error"] for p in isolation.registry_problems(second)))
        code, _ = self.run_check()
        self.assertEqual(code, 0)
        path = self.items.parent / "report.json"
        official = load_taskset(str(self.items / "official"))
        # The registry file and items folder named in the report are the defaults: the two-argument call works.
        isolation.verify_report(path, official)
        # A generated set the main registry lists verifies only against a report made from the main registry.
        main_set = next(name for role, name, _ in isolation.roster(json.loads(isolation.REGISTRY.read_text()))
                        if role == "official")
        with self.assertRaisesRegex(isolation.IsolationError, "verify it against a report made from"):
            isolation.verify_report(path, isolation.TaskSet(main_set, "eval", (), "0" * 64))

    def test_verify_refuses_a_pass_the_evidence_contradicts(self):
        code, report = self.run_check()
        self.assertEqual(code, 0)
        gray, lt = "gray decode parity", "abs_diff8 less-than"
        self.assertTrue(report["allowed_partial_matches"][gray]["matches"], "the fixture allows a gray parity match")

        def move_coverage(r):
            rows = [row for rows in r["train_vs_held"]["function"]["layers"]["coverage"].values() for row in rows]
            give = next(row for row in rows if row[-1] > 1)
            take = next(row for row in rows if row[:2] != give[:2])
            give[-1], take[-1] = give[-1] - 1, take[-1] + 1  # the same total, one family pair short

        def full_beside_allowed(r):
            r["train_vs_held"]["function"]["layers"]["same_shape"].append({"eval": "x/a", "train": "y/b", "full": True})
            extra = {**r["allowed_partial_matches"][gray]["matches"][0], "eval": "x/c"}
            r["train_vs_held"]["function"]["allowed_partial_matches"].append(extra)
            r["allowed_partial_matches"][gray]["matches"].append(extra)
            r["allowed_partial_matches"][gray]["count"] += 1

        def other_rule(r):
            for m in r["train_vs_held"]["function"]["allowed_partial_matches"]:
                m["rule"] = lt
            r["allowed_partial_matches"][lt] = {"count": r["allowed_partial_matches"][gray]["count"], "matches": [
                {**m, "rule": lt} for m in r["allowed_partial_matches"][gray]["matches"]]}
            r["allowed_partial_matches"][gray] = {"count": 0, "matches": []}

        path, sets = self.items.parent / "report.json", self.items.parent / "sets.json"
        official = load_taskset(str(self.items / "official"))
        isolation.verify_report(path, official, sets, self.items)
        for label, edit in (("passed false", lambda r: r.update(passed=False)),
                            ("a problem listed", lambda r: r.update(problems=[{"kind": "function"}])),
                            ("a problem counted", lambda r: r.update(problem_counts={"function": 1})),
                            ("failing train evidence", lambda r: r["train_vs_held"]["function"].update(
                                matches=[{"eval": "x", "train": "y"}])),
                            ("failing held evidence", lambda r: r["dev_vs_official"]["function"].update(
                                failing=[{"eval": "x"}])),
                            ("a held section missing", lambda r: r.pop("val_vs_hand_heldout")),
                            ("a shared identity", lambda r: r.update(identity=[{"id": "x", "sets": ["a", "b"]}])),
                            ("identity evidence missing", lambda r: r.pop("identity")),
                            ("a training operation", lambda r: r["train_vs_held"].update(
                                operation=[{"operation": "x", "held_items": ["a/b"]}])),
                            ("flagged training text", lambda r: r["train_vs_held"]["text"].update(
                                flagged=[{"eval": "a/b"}])),
                            ("text evidence missing", lambda r: r["train_vs_held"].pop("text")),
                            ("train function evidence missing", lambda r: r["train_vs_held"].update(function=None)),
                            ("a held identity", lambda r: r["val_vs_official"].update(identity=["a/b"])),
                            ("held identity evidence missing", lambda r: r["dev_vs_official"].pop("identity")),
                            ("the recorded section missing", lambda r: r.pop("official_vs_hand_heldout")),
                            ("a text identity hit counted, none flagged", lambda r: r["train_vs_held"]["text"][
                                "summary"].update(identity_matches=1)),
                            ("a flagged count with an empty list", lambda r: r["train_vs_held"]["text"][
                                "summary"].update(flagged=1)),
                            ("similarity at the threshold", lambda r: r["train_vs_held"]["text"]["summary"][
                                "max_5gram_jaccard"].update(max=r["train_vs_held"]["text"]["summary"]["threshold"])),
                            ("text over another set size", lambda r: r["train_vs_held"]["text"]["summary"].update(
                                train=r["train_vs_held"]["text"]["summary"]["train"] + 1)),
                            ("a layer match no list accounts for", lambda r: r["train_vs_held"]["function"][
                                "layers"]["same_shape"].append({"eval": "a/b", "train": "c/d", "full": True})),
                            ("no coverage", lambda r: r["train_vs_held"]["function"]["layers"].update(
                                coverage={"undecided": []})),
                            ("coverage one pair short", lambda r: r["train_vs_held"]["function"]["layers"][
                                "coverage"]["compared"][0].__setitem__(-1, r["train_vs_held"]["function"]["layers"][
                                    "coverage"]["compared"][0][-1] - 1)),
                            ("no held coverage", lambda r: r["dev_vs_official"]["function"].update(
                                coverage={"undecided": []})),
                            ("a rule summary counting a match it does not list", lambda r: r[
                                "allowed_partial_matches"]["abs_diff8 less-than"].update(count=1)),
                            ("coverage moved from one family pair to another", move_coverage),
                            ("a full match beside an unrelated allowed entry", full_beside_allowed),
                            ("an allowed match under a rule that does not accept it", other_rule)):
            with self.subTest(label), self.assertRaisesRegex(isolation.IsolationError, "says pass but"):
                bad = json.loads(path.read_text())
                edit(bad)
                (self.items.parent / "bad.json").write_text(json.dumps(bad))
                isolation.verify_report(self.items.parent / "bad.json", official, sets, self.items)

    def test_verify_requires_six_roles_and_each_run_condition(self):
        official = load_taskset(str(self.items / "official"))
        sets, path = self.items.parent / "sets.json", self.items.parent / "report.json"
        extra = {**self.registry, "active": {**self.registry["active"], "extra": []}}
        sets.write_text(json.dumps(extra))
        with self.assertRaises(isolation.IsolationError):
            isolation.verify_report(path if path.exists() else sets, official, sets, self.items)
        archive = str(self.items / "retired" / "official.manifest.jsonl")
        source = self.items / "retired" / "official.manifest.jsonl"
        for label, role, change, pattern in (
                ("seed", "official", {"seed": 2}, "seed 1, the registry requires 2"),
                ("required exclusion", "train", {"exclude": [archive]}, "was not generated excluding"),
                ("dev source", "dev", {"source": {"manifest": str(source), "sha256": isolation.file_sha256(source)}},
                 "not rebuilt from")):
            with self.subTest(label):
                original = dict(self.registry["active"][role][0])
                self.registry["active"][role][0].update(change)
                code, _ = self.run_check()
                self.assertEqual(code, 0, "the check itself passes; verify_report holds the condition")
                with self.assertRaisesRegex(isolation.IsolationError, pattern):
                    isolation.verify_report(path, official, sets, self.items)
                self.registry["active"][role][0] = original

    def test_full_match_in_either_direction_between_held_sets(self):
        # dfe9098a45b9afce's whole output is official 3e2ecd3f5d812ea3's debounced output (which adds a falling pulse);
        # 11ed1705ce912fc9 supplies official 0d4a2b9e4cd926b4's whole output (and adds a pulse): the reverse case.
        dev_rows = [("debounce", {"edge": "none", "k": 7, "reset_low": False, "reset_value": 0}),
                    ("debounce", {"edge": "fall", "k": 3, "reset_low": False, "reset_value": 0})]
        off_rows = [("debounce", {"edge": "fall", "k": 7, "reset_low": False, "reset_value": 0}),
                    ("debounce", {"edge": "none", "k": 3, "reset_low": False, "reset_value": 0})]
        self.assertEqual([identity(f, p) for f, p in dev_rows], ["dfe9098a45b9afce", "11ed1705ce912fc9"])
        self.assertEqual([identity(f, p) for f, p in off_rows], ["3e2ecd3f5d812ea3", "0d4a2b9e4cd926b4"])
        with tempfile.TemporaryDirectory() as tmp:
            dev = load_taskset(str(generated_set(Path(tmp) / "dev", "dev", dev_rows)))
            official = load_taskset(str(generated_set(Path(tmp) / "official", "eval", off_rows)))
            section, problems = isolation.held_pair("dev_vs_official", [dev], [official], 1, "full", True)
            pairs = {(m["eval"].split("/")[-1], m["train"].split("/")[-1], m["full"], m["full_reverse"])
                     for m in section["function"]["failing"] if m["layer"] == "same_shape"}
            self.assertIn(("dfe9098a45b9afce", "3e2ecd3f5d812ea3", True, False), pairs)
            self.assertIn(("11ed1705ce912fc9", "0d4a2b9e4cd926b4", False, True), pairs)
            self.assertEqual({p["kind"] for p in problems}, {"held_function"})
            # Official against hand-heldout is measured and reported, never failing.
            section, problems = isolation.held_pair("official_vs_hand_heldout", [official], [dev], 1, "record", True)
            self.assertEqual(problems, [])
            self.assertTrue(section["full_either_way"])

    def test_header_role_disagreement_reported(self):
        active = self.registry["active"]
        active["dev"], active["official"] = (
            [{"set": active["official"][0]["set"], "count": 2}], [{"set": active["dev"][0]["set"], "count": 1}])
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual({p["set"] for p in report["problems"] if p["kind"] == "header_role"},
                         {str(self.items / "official"), str(self.items / "dev")})

    def test_incomplete_search_and_undecided_pair_fail(self):
        sets = {role: [] for role in isolation.ROLES}
        sets["train"] = [load_taskset(str(self.items / "train"))]
        sets["official"] = [load_taskset(str(self.items / "official"))]
        real = funcdedupe.run_layers
        for label, extra in (("incomplete", {"incomplete_searches": [{"eval": "e", "train": "t"}]}),
                             ("undecided", {"coverage": {"compared": [], "decided_by_kind": [],
                                                         "decided_by_operation": [],
                                                         "undecided": [["gray", "gray", "gray_code", "gray_code", 1]]}})):
            with self.subTest(label), patch.object(funcdedupe, "run_layers",
                                                   side_effect=lambda *a, **k: {**real(*a, **k), **extra}):
                _, problems = isolation.train_vs_held(sets, self.registry, 1)
                self.assertEqual({p["kind"] for p in problems},
                                 {"incomplete_search" if label == "incomplete" else "coverage_undecided"})

    def test_verify_report(self):
        sets = self.items.parent / "sets.json"
        code, report = self.run_check()
        self.assertEqual(code, 0)
        path = self.items.parent / "report.json"
        official = load_taskset(str(self.items / "official"))

        def verify(taskset=official):
            isolation.verify_report(path, taskset, sets, self.items)

        def refused(pattern: str):
            return self.assertRaisesRegex(isolation.IsolationError, pattern)

        verify()
        # A hand set is in the main registry too: only a report made from that registry covers it.
        with refused("verify it against a report made from"):
            verify(load_taskset("hand-heldout"))
        with patch.object(isolation, "REGISTRY", sets):
            verify(load_taskset("hand-heldout"))
        with refused("does not cover"):
            verify(load_taskset(str(self.extra["dev-hand"])))
        # A covered set's file changes: its digest no longer matches.
        train_spec = next(p for p in (self.items / "train").iterdir() if p.is_dir()) / "spec.md"
        train_spec.write_text(train_spec.read_text() + " ")
        with refused("train"):
            verify()
        shutil.copy(self.src / "train" / train_spec.parent.name / "spec.md", train_spec)
        verify()
        # An unregistered folder appears under items/.
        shutil.copytree(self.items / "dev", self.items / "dev-extra")
        with refused("unregistered"):
            verify()
        shutil.rmtree(self.items / "dev-extra")
        # The roster in the report is not the registry's: a set dropped, a role swapped, a count past the registry's.
        for label, edit in (("dropped", lambda r: r["sets"].pop()),
                            ("role", lambda r: r["sets"][0].update(role="dev")),
                            ("count", lambda r: r["sets"][0].update(items=r["sets"][0]["items"] + 1))):
            with self.subTest(label), refused("roster|changed since|roles are not exactly"):
                bad = json.loads(path.read_text())
                edit(bad)
                (self.items.parent / "bad.json").write_text(json.dumps(bad))
                isolation.verify_report(self.items.parent / "bad.json", official, sets, self.items)
        # The checker or the operation definitions change after the report.
        for key in ("checker_sha256", "definitions_sha256", "operations_sha256"):
            with self.subTest(key), refused(key):
                bad = {**json.loads(path.read_text()), key: "0" * 64}
                (self.items.parent / "bad.json").write_text(json.dumps(bad))
                isolation.verify_report(self.items.parent / "bad.json", official, sets, self.items)
        # An archive changes: reported apart from the active verdict, and the report no longer verifies.
        archive = self.items / "retired" / "zerocount.manifest.jsonl"
        original = archive.read_bytes()
        archive.write_bytes(original + b"\n")
        with refused("pinned digest"):
            verify()
        code, changed = self.run_check()
        self.assertEqual((code, changed["verdict"]["active"], changed["verdict"]["archives"]), (0, "pass", "changed"))
        self.assertFalse(changed["archives"][str(archive)]["intact"])
        archive.write_bytes(original)
        code, report = self.run_check()
        verify()
        sets.write_text(sets.read_text() + "\n")
        with refused("registry_sha256"):
            verify()
        report["verdict"]["active"] = "fail"
        path.write_text(json.dumps(report))
        with refused("active verdict"):
            verify()

def build(family: str, params: dict, label: str) -> funcdedupe.Design:
    item = build_item(FAMILIES[family], params, item_rng("iso", 1, 0, "surface"), item_rng("iso", 1, 0, "stimulus"))
    return funcdedupe.design_from_item(item, label)


def hand(spec: str, task: str) -> funcdedupe.Design:
    return next(d for d in funcdedupe.load_set(spec) if d.name.endswith(f"/{task}"))


def with_bits(match: dict, bits: dict, inputs: dict | None = None) -> dict:
    """``match`` with the same shared bits under every one of its input mappings (and the top level)."""
    maps = [{**m, "bits": bits, "outputs": {}, **({"inputs": inputs} if inputs else {})} for m in match["mappings"]]
    return {**match, "bits": bits, "outputs": {}, "mappings": maps}


class PinnedExceptions(unittest.TestCase):
    """Exactly two partial matches are accepted, each pinned on both sides; every neighbouring match must fail."""

    @classmethod
    def setUpClass(cls):
        cls.rules = json.loads((ROOT / "isolation_sets.json").read_text())["allowed_partial"]

    def verdict(self, layer: str, match: dict, train: list, held: list) -> str | None:
        return isolation.allowed_by(layer, match, self.rules, {d.name: d for d in train}, {d.name: d for d in held})

    def one_match(self, e, t) -> dict:
        _, found, _, _, _ = funcdedupe.compare_one((e, [(0, t)]))
        self.assertEqual(len(found), 1, found)
        return found[0]

    def test_abs_diff8_less_than(self):
        abs_diff8 = hand("hand-heldout", "abs_diff8")
        accepted = {
            "d8d4348ea869e60b": {"flags": ["ne", "lt", "gt"], "n": 8, "signed": False},
            "add8d261aa82255e": {"flags": ["gt", "ge"], "n": 8, "signed": False},
        }
        for item_id, params in accepted.items():
            with self.subTest(item_id):
                self.assertEqual(identity("compare", params), item_id)
                t = build("compare", params, f"train/{item_id}")
                match = self.one_match(abs_diff8, t)
                self.assertEqual(list(match["bits"]), ["a_lt_b[0]"])
                self.assertEqual(self.verdict("same_shape", match, [t], [abs_diff8]), "abs_diff8 less-than")
                hit = match["bits"]["a_lt_b[0]"][0]
                lt = hit.lstrip("~").split("[")[0]
                flipped = hit[1:] if hit.startswith("~") else f"~{hit}"  # the same port in the other polarity
                first = match["mappings"][0]
                for label, m in (
                        ("full", {**match, "full": True}),
                        ("other held item", {**match, "eval": "x/abs"}),
                        ("other held bit", with_bits(match, {"d[0]": match["bits"]["a_lt_b[0]"]})),
                        ("bit 1 of a one-bit port", with_bits(match, {"a_lt_b[0]": [f"{lt}[1]"]})),
                        ("held bit 1 of a one-bit port", with_bits(match, {"a_lt_b[1]": [f"{lt}[0]"]})),
                        ("empty training hits", with_bits(match, {"a_lt_b[0]": []})),
                        ("undeclared training port", with_bits(match, {"a_lt_b[0]": ["lt_x[0]"]})),
                        ("allowed port in the other polarity", with_bits(match, {"a_lt_b[0]": [flipped]})),
                        ("a prohibited hit under a second mapping",
                         {**match, "mappings": [first, {**first, "bits": {"a_lt_b[0]": [flipped]}}]}),
                        ("no input mapping", with_bits(match, match["bits"], inputs={"x": "y"})),
                        ("a mapping onto undeclared inputs",
                         with_bits(match, match["bits"], inputs={n: f"{n}_x" for n, _ in t.inputs})),
                        ("both operands onto one input",
                         with_bits(match, match["bits"], inputs={n: "a" for n, _ in t.inputs})),
                        ("a whole-output mapping contradicting the bits",
                         {**match, "mappings": [{**m, "outputs": {"a_lt_b": [flipped.split("[")[0]]}}
                                                for m in match["mappings"]]}),
                        ("a whole-output mapping missing",
                         {**match, "mappings": [{**m, "outputs": {}} for m in match["mappings"]]})):
                    with self.subTest(label):
                        self.assertIsNone(self.verdict("same_shape", m, [t], [abs_diff8]))
                self.assertIsNone(self.verdict("common_width", match, [t], [abs_diff8]))
        # The saturating subtractor's clipping flag is a < b on all 65,536 operand pairs: a training family the rule
        # does not name.
        params = {"n": 8, "op": "sub", "signed": False, "flag": True}
        self.assertEqual(identity("satarith", params), "ef0b35e385bc15d1")
        t = build("satarith", params, "train/ef0b35e385bc15d1")
        match = self.one_match(abs_diff8, t)
        self.assertEqual(list(match["bits"]), ["a_lt_b[0]"])
        self.assertIsNone(self.verdict("same_shape", match, [t], [abs_diff8]))
        # A bitcount bit against abs_diff8: another training family and bit.
        pop = build("bitcount", {"count": "ones", "n": 8}, "train/pop")
        forged = {"eval": abs_diff8.name, "train": pop.name, "full": False,
                  "mappings": [{"inputs": {}, "outputs": {}, "bits": {"a_lt_b[0]": [f"{pop.outputs[0][0]}[0]"]}}]}
        self.assertIsNone(self.verdict("same_shape", forged, [pop], [abs_diff8]))

    def test_every_input_mapping_is_reported(self):
        # Comparator lt and gt against abs_diff8: a_lt_b is lt with the operands in order and gt with them swapped.
        abs_diff8 = hand("hand-heldout", "abs_diff8")
        t = build("compare", {"flags": ["lt", "gt"], "n": 8, "signed": False}, "train/ltgt")
        match = self.one_match(abs_diff8, t)
        self.assertEqual(len(match["mappings"]), 2)
        self.assertEqual(len({tuple(m["bits"]["a_lt_b[0]"]) for m in match["mappings"]}), 2)

    def test_gray_decode_parity(self):
        rule = "gray decode parity"
        g6 = build("gray", {"dir": "g2b", "n": 6}, "dev/g6")
        g5 = build("gray", {"dir": "g2b", "n": 5}, "dev/g5")
        ones6 = build("bitcount", {"count": "ones", "n": 6}, "train/ones6")
        zeros5 = build("bitcount", {"count": "zeros", "n": 5}, "train/zeros5")
        zeros6 = build("bitcount", {"count": "zeros", "n": 6}, "train/zeros6")
        gd6, pop8 = hand("hand-heldout", "gray_decode6"), hand("hand-train", "popcount8")
        g8 = build("gray", {"dir": "g2b", "n": 8}, "dev/g8")
        out = {d.name: d.outputs[0][0] for d in (g6, g5, ones6, zeros5, zeros6, g8)}
        for e, t, sign in ((g6, ones6, ""), (g6, zeros6, ""), (g5, zeros5, "~"), (gd6, ones6, ""), (g8, pop8, "")):
            with self.subTest(f"{e.name} vs {t.name}"):
                match = self.one_match(e, t)
                eport = out.get(e.name, "bin")
                tport = out.get(t.name, "n")
                self.assertEqual(match["bits"], {f"{eport}[0]": [f"{sign}{tport}[0]"]})
                self.assertEqual(self.verdict("same_shape", match, [t], [e]), rule)
        match = self.one_match(g6, ones6)
        b2g = build("gray", {"dir": "b2g", "n": 6}, "dev/b2g6")
        h84 = build("hamming", {"code": "8_4", "data_order": "desc", "first_at": "msb", "op": "decode"}, "dev/h84")
        real = self.one_match(h84, pop8)  # the SECDED corrected flag is the parity of the code bits
        self.assertEqual(self.verdict("same_shape", real, [pop8], [h84]), None, "a parity bit of another family")
        ep, tp = out[g6.name], out[ones6.name]
        cmp6 = build("compare", {"flags": ["lt", "eq"], "n": 6, "signed": False}, "train/cmp")
        cases = {
            "bit 1 vs bit 1": (with_bits(match, {f"{ep}[1]": [f"{tp}[1]"]}), ones6, g6),
            "bit 0 vs bit 1": (with_bits(match, {f"{ep}[0]": [f"{tp}[1]"]}), ones6, g6),
            "wrong polarity": (with_bits(match, {f"{ep}[0]": [f"~{tp}[0]"]}), ones6, g6),
            "held port named only by suffix": (with_bits(match, {"other[0]": [f"{tp}[0]"]}), ones6, g6),
            "count port named only by suffix": (with_bits(match, {f"{ep}[0]": ["other[0]"]}), ones6, g6),
            "training input port": (with_bits(match, {f"{ep}[0]": [f"{ones6.inputs[0][0]}[0]"]}), ones6, g6),
            "empty training hits": (with_bits(match, {f"{ep}[0]": []}), ones6, g6),
            "gray encode": ({**match, "eval": b2g.name}, ones6, b2g),
            "other training family": ({**match, "train": cmp6.name}, cmp6, g6),
            "full": ({**match, "full": True}, ones6, g6),
            "a prohibited hit under a second mapping": (
                {**match, "mappings": match["mappings"] + [{**match["mappings"][0], "bits": {f"{ep}[1]": [f"{tp}[1]"]}}]},
                ones6, g6),
        }
        for label, (m, t, e) in cases.items():
            with self.subTest(label):
                self.assertIsNone(self.verdict("same_shape", m, [t], [e]))
        self.assertIsNone(self.verdict("fsm", match, [ones6], [g6]), "a layer the rule does not name")
        # Common width: a 12-bit decode against a 6-bit ones-count, rebuilt at shared widths.
        g12 = build("gray", {"dir": "g2b", "n": 12}, "dev/g12")
        layers = funcdedupe.run_layers([g12], [ones6], 1, ("common_width",))
        [cw] = layers["common_width"]
        self.assertEqual(self.verdict("common_width", cw, [ones6], [g12]), rule)
        width = next(iter(cw["bits_by_width"]))
        [(hb, tbs)] = cw["bits_by_width"][width].items()
        for label, bits in (("held bit 1", {hb.replace("[0]", "[1]"): tbs}), ("empty hits", {hb: []}),
                            ("held port by suffix", {"other[0]": tbs}),
                            ("count port by suffix", {hb: ["other[0]"]}),
                            ("count bit past its width", {hb: [tbs[0].replace("[0]", "[9]")]})):
            with self.subTest(f"common width: {label}"):
                bad = {**cw, "bits_by_width": {**cw["bits_by_width"], width: bits}}
                self.assertIsNone(self.verdict("common_width", bad, [ones6], [g12]))
        self.assertIsNone(self.verdict("common_width", {**cw, "eval_variant": 'gray:{"dir": "b2g"}'}, [ones6], [g12]))

if __name__ == "__main__":
    unittest.main()
