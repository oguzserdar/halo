"""The paid gate refuses a report that says pass but whose own evidence says otherwise. The six-set fixture and the
real isolation check come from test_isolation.Isolation; the sampler is sent through eval/paid_requests.py with the
real verify_report bound to that fixture's registry and items. No request leaves the process."""

import functools
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import isolation  # noqa: E402
from eval import paid_requests  # noqa: E402
from tasksets import load_taskset  # noqa: E402
import test_isolation  # noqa: E402
import test_sampler_resume as sampler  # noqa: E402

REAL_VERIFY = isolation.verify_report


class PaidGateOnContradictingReports(unittest.TestCase):
    setUpClass = classmethod(test_isolation.Isolation.setUpClass.__func__)
    setUp = test_isolation.Isolation.setUp
    run_check = test_isolation.Isolation.run_check

    def gate(self, report: dict) -> tuple:
        """(exit status, requests sent) of a hand-heldout sampler run gated by ``report``."""
        path = self.items.parent / "report-variant.json"
        path.write_text(json.dumps(report))
        verify = functools.partial(REAL_VERIFY, registry_path=self.items.parent / "sets.json", items=self.items)
        # The fixture's registry stands in for the main one, which alone may cover hand-heldout.
        with tempfile.TemporaryDirectory() as tmp, patch.object(isolation, "verify_report", verify), \
                patch.object(isolation, "REGISTRY", self.items.parent / "sets.json"):
            return sampler.sample(sampler.argv(Path(tmp) / "a.jsonl", "--isolation-report", path), sampler.reply)

    def test_a_pass_contradicted_by_its_own_evidence_is_refused_before_any_request(self):
        code, report = self.run_check()
        self.assertEqual((code, report["verdict"]["active"]), (0, "pass"))
        status, sent = self.gate(report)
        self.assertEqual((status, len(sent)), (0, sampler.SLOTS), "the untouched passing report lets the run through")
        contradictions = {
            "passed false": {**report, "passed": False},
            "a problem listed": {**report, "problems": [{"kind": "function"}]},
            "a failing dev-vs-official match": {**report, "dev_vs_official": {
                **report["dev_vs_official"],
                "function": {**report["dev_vs_official"]["function"], "failing": [{"eval": "x", "train": "y"}]}}},
            "a seventh role": {**report, "sets": report["sets"] + [{**report["sets"][0], "role": "extra"}]},
            "another checker": {**report, "checker_sha256": "0" * 64},
            "two sets in one role": {**report, "sets": report["sets"] + [report["sets"][-1]]},
        }
        for label, variant in contradictions.items():
            with self.subTest(label):
                status, sent = self.gate(variant)
                self.assertIn("no passing isolation report", str(status))
                self.assertEqual(sent, [])
                with self.assertRaises(SystemExit), patch.object(isolation, "REGISTRY", self.items.parent / "sets.json"):
                    with patch.object(isolation, "verify_report", functools.partial(
                            REAL_VERIFY, registry_path=self.items.parent / "sets.json", items=self.items)):
                        paid_requests.verify_isolation(load_taskset("hand-heldout"),
                                                       self.items.parent / "report-variant.json")


    def test_the_global_gate_takes_no_registry_the_report_names(self):
        code, _ = self.run_check()
        self.assertEqual(code, 0)
        report = self.items.parent / "report.json"
        with patch.object(isolation, "REGISTRY", self.items.parent / "sets.json"):
            paid_requests.verify_all_sets(report)  # the same report passes where its registry is the main one
        with self.assertRaisesRegex(SystemExit, "verify it against a report made from"):
            paid_requests.verify_all_sets(report)  # the report names its own registry, not isolation_sets.json


if __name__ == "__main__":
    unittest.main()
