"""eval_budget.py: SFT's charge comes from its own app's billing rows, complete only with a row for every hour from
launch to end and the end hour over, else the launcher's upper bound when higher; the evals' worst case is every
answer at max_tokens. No Modal call is made.

    VERILOG_DIR=<competition/verilog checkout> python3 -m unittest test_eval_budget
"""

import datetime
import json
import os
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import budget_ledger  # noqa: E402
import eval_budget  # noqa: E402

UTC = datetime.UTC
LAUNCHED = datetime.datetime(2026, 12, 5, 9, 36, tzinfo=UTC)
ENDED = datetime.datetime(2026, 12, 5, 10, 20, tzinfo=UTC)
LATER = datetime.datetime(2026, 12, 5, 13, 0, tzinfo=UTC)  # the end hour (10:00) plus one hour plus the 2 h margin
HERE = Path(__file__).parent
PLANS_8K = [str(HERE / "eval-base-dev-n1-8k.json"), str(HERE / "eval-sft-dev-n1-8k.json")]
APP = "ap-sft"


def row(cost, hour, object_id=APP):
    return {"object_id": object_id, "description": "halo-chip-g", "environment": "main",
            "interval_start": f"2026-12-05T{hour:02d}:00:00", "cost": cost}


class Billed(unittest.TestCase):
    def test_every_hour_from_launch_to_end_is_needed(self):
        self.assertEqual(eval_budget.billed([row("3.00", 9), row("2.00", 10), row("9.99", 10, "ap-other")], APP,
                                            LAUNCHED, ENDED, LATER), (Decimal("5.00"), True))
        self.assertEqual(eval_budget.billed([row("2.00", 10)], APP, LAUNCHED, ENDED, LATER),
                         (Decimal("2.00"), False), "a missing launch hour is never masked by a later row")
        self.assertEqual(eval_budget.billed([row("3.00", 9)], APP, LAUNCHED, ENDED, LATER),
                         (Decimal("3.00"), False), "a missing end hour is never masked by an earlier row")
        self.assertEqual(eval_budget.billed([row("3.00", 9), row("2.00", 10)], APP, LAUNCHED, ENDED, ENDED)[1], False,
                         "the end hour is not over yet")
        self.assertEqual(eval_budget.billed([row("3.00", 9), row("2.00", 10)], APP, LAUNCHED, ENDED,
                                            LATER - datetime.timedelta(seconds=1))[1], False,
                         "rows are final only after the collection margin")

    def test_incomplete_billing_charges_the_upper_bound_when_higher(self):
        reservation = {"app_id": APP, "launched_utc": LAUNCHED.isoformat()}
        spend, rows = {"billed_at_most_usd": 8.40}, [row("3.00", 9), row("2.00", 10)]
        self.assertEqual(eval_budget.sft_charge(spend, ENDED, [row("2.00", 10)], reservation, LATER, Decimal("1")),
                         (Decimal("8.4"), False))
        self.assertEqual(eval_budget.sft_charge(spend, ENDED, rows, reservation, LATER, Decimal("5.00")),
                         (Decimal("5.00"), True))
        for minimum in (Decimal("5.01"), None):
            self.assertEqual(eval_budget.sft_charge(spend, ENDED, rows, reservation, LATER, minimum),
                             (Decimal("8.4"), False), "below the run's minimum, or no minimum known, is not final")
        zero = [row("0", 9), row("0", 10)]
        self.assertEqual(eval_budget.sft_charge(spend, ENDED, zero, reservation, LATER, Decimal("0")),
                         (Decimal("8.4"), False), "a $0 bill is never final")

    def test_the_minimum_is_the_reported_minutes_on_the_gpus(self):
        steps = [{"minutes": 0.5}, {"minutes": 13.5}]
        self.assertEqual(eval_budget.minimum_usd(steps, 2), Decimal("2.31"))  # 834 s x 2 x $0.001386/s = 2.3118
        self.assertIsNone(eval_budget.minimum_usd(None, 2))


class WorstCase(unittest.TestCase):
    def test_each_plan_is_priced_at_its_own_max_tokens(self):
        self.assertEqual(eval_budget.plan_usd(HERE / "eval-base-dev-n1.json"), Decimal("7.33"))
        self.assertEqual([eval_budget.plan_usd(Path(p)) for p in PLANS_8K], [Decimal("5.48")] * 2)

    def test_the_pair_fits_half_of_what_is_left(self):
        self.assertTrue(eval_budget.pair_fits(Decimal("10.96"), PLANS_8K)["fits"])
        self.assertFalse(eval_budget.pair_fits(Decimal("10.95"), PLANS_8K)["fits"])


class Command(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.ledger = self.tmp / "budget.json"
        self.ledger.write_text(json.dumps({"total_usd": "15", "reservations": [
            {"run": "s1", "kind": "sft", "cap_usd": "9.00", "charged_usd": None, "app_id": APP,
             "launched_utc": LAUNCHED.isoformat()}]}))
        (self.tmp / "G-results" / "s1").mkdir(parents=True)
        (self.tmp / "G-results" / "s1" / "report.json").write_text(json.dumps([{"step": "sft", "minutes": 1.0}]))
        self.report = self.tmp / "billing.json"
        self.report.write_text(json.dumps([row("0.10", 9), row("0.20", 10)]))
        for mock in (patch.dict(os.environ, {"HALO_BUDGET_LEDGER": str(self.ledger)}),
                     patch.object(eval_budget, "HERE", self.tmp), patch("sys.stdout")):
            mock.start()
            self.addCleanup(mock.stop)

    def spend(self, **fields):
        (self.tmp / "G-results" / "s1" / "spend.json").write_text(json.dumps(
            {"stamp": "s1", "billed_at_most_usd": 4.10, "termination": "returned", **fields}))

    def main(self, now, *extra):
        with patch.object(eval_budget, "utcnow", lambda: now):
            return eval_budget.main(["--sft-run", "s1", "--report", str(self.report), "--plans", *PLANS_8K, *extra])

    def charged(self):
        return json.loads(self.ledger.read_text())["reservations"][0]["charged_usd"]

    def test_it_settles_the_final_bill_and_the_upper_bound_before(self):
        self.spend(ended_utc=ENDED.isoformat())
        self.assertEqual(self.main(ENDED), 1, "upper bound $4.10 leaves $5.45 a share, under $5.48")
        self.assertIsNone(self.charged(), "no --settle")
        with self.assertRaisesRegex(SystemExit, "not final"):
            self.main(LATER - datetime.timedelta(seconds=1), "--settle")
        self.assertIsNone(self.charged(), "nothing settles before the end hour plus the margin")
        self.assertEqual(self.main(LATER, "--settle"), 0)  # $0.30 is above the minimum of 0.95 min on one GPU
        self.assertEqual(self.charged(), "0.30")

    def test_a_bill_below_the_minimum_or_without_a_step_report_never_settles(self):
        self.spend(ended_utc=ENDED.isoformat())
        for report in ([{"step": "sft", "minutes": 4.0}], None):  # 3.95 min on one GPU: at least $0.32
            path = self.tmp / "G-results" / "s1" / "report.json"
            path.write_text(json.dumps(report)) if report else path.unlink()
            with self.subTest(report=report), self.assertRaisesRegex(SystemExit, "not final"):
                self.main(LATER, "--settle")
        self.assertIsNone(self.charged())

    def test_a_run_whose_end_was_not_confirmed_keeps_its_whole_reservation(self):
        for termination in ("unconfirmed", None):
            self.spend(ended_utc=ENDED.isoformat(), termination=termination)
            if termination is None:
                (self.tmp / "G-results" / "s1" / "spend.json").write_text(json.dumps(
                    {"stamp": "s1", "billed_at_most_usd": 4.10, "ended_utc": ENDED.isoformat()}))
            with self.subTest(termination=termination), self.assertRaisesRegex(SystemExit, "not confirmed"):
                self.main(LATER, "--settle")
            seen = []
            with self.subTest(termination=termination), patch.object(
                    eval_budget, "pair_fits", lambda left, plans: seen.append(left) or {"fits": False}):
                self.main(LATER)  # the preview: the whole $9.00 reservation held, not the $0.30 billed so far
            ledger = json.loads(self.ledger.read_text())
            self.assertEqual(seen, [budget_ledger.ceiling(ledger) - budget_ledger.committed(ledger)])
        self.assertIsNone(self.charged())

    def test_an_end_time_missing_or_before_the_launch_is_refused(self):
        for fields, pattern in (({}, "no ended_utc"),
                                ({"ended_utc": (LAUNCHED - datetime.timedelta(hours=1)).isoformat()}, "before the launch")):
            self.spend(**fields)
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, pattern):
                self.main(LATER, "--settle")
        self.assertIsNone(self.charged())


if __name__ == "__main__":
    unittest.main()
