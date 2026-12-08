"""What is left of the night's budget after the SFT run, from Modal's own billing report, and which evals fit.

    python3 eval_budget.py --sft-run <stamp> --plans <base plan> <sft plan> [--report billing.json] [--settle]

The SFT run's app id and launch time come from its reservation in the budget ledger (HALO_BUDGET_LEDGER), its end
from G-results/<stamp>/spend.json, which must carry ended_utc no earlier than the launch. Its cost is the sum of that
app's hourly billing rows, final only with a row for every hour from the launch hour to the end hour and the end hour
over by COLLECTION_MARGIN (Modal reports full hours and collects with a delay). Until then the charge is the larger of
what is billed and the launcher's own upper bound (seconds from launch at published prices): a missing charge never
counts as zero. --settle writes the final bill into the ledger and is refused before then; a bill of $0 or below the
run's minimum (its report's step minutes on its GPUs at the H200 price) is not final. It then prints whether both
plans fit their half of what is left at the true worst case (every answer at the plan's own max_tokens).

Worst case of one eval job (2 x H100 Sandbox at SANDBOX_DOLLARS_PER_SECOND), on the launch clock: PREFLIGHT_S for the
local checks, STARTUP_S for the image and vLLM (step E measured 7.4 min) and CHECKS_S for the gate, plus requests x
max_tokens at step E's measured TOKENS_PER_S, plus one max_tokens answer per step at one request's share of that
throughput. Costs round up to the cent.
"""

import argparse
import datetime
import json
import subprocess
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from pathlib import Path

import budget_ledger
from paid_preflight import MODAL_CLI
from sample_job import load_plan

HERE = Path(__file__).parent
# modal.com/pricing, 5 Dec: H100 SXM5 $0.001192/s; a Sandbox pays CPU and memory at 3x list.
SANDBOX_DOLLARS_PER_SECOND = 2 * 0.001192 + 8 * 0.00003942 + 48 * 0.00000667
SANDBOX_CPUS, SANDBOX_MEMORY_MIB = 8.0, 48 * 1024
PREFLIGHT_S = 5 * 60  # local isolation and plan checks, which run on the launch clock before the sandbox exists
STARTUP_S, CHECKS_S = 12 * 60, 3 * 60
TOKENS_PER_S = 3700  # step E: 800 answers, 618k tokens in 2.8 min, 64 in flight
IN_FLIGHT = 64
COLLECTION_MARGIN = datetime.timedelta(hours=2)  # Modal collects usage with a delay; an hour's row is final after it
PRICED_FLAGS = ("--max-requests", "--max-tokens")
H200_DOLLARS_PER_SECOND = 0.001386  # modal.com/pricing, 5 Dec


def worst_case_seconds(requests: int, steps: int, max_tokens: int) -> float:
    """The longest a sampling job of ``requests`` answers in ``steps`` steps can run, every answer at max_tokens."""
    return (PREFLIGHT_S + STARTUP_S + CHECKS_S + requests * max_tokens / TOKENS_PER_S
            + steps * max_tokens / (TOKENS_PER_S / IN_FLIGHT))


def worst_case_usd(seconds: float) -> Decimal:
    return Decimal(str(seconds * SANDBOX_DOLLARS_PER_SECOND)).quantize(Decimal("0.01"), rounding=ROUND_UP)


def arg(command: list[str], flag: str) -> str:
    """The value after ``flag``. SystemExit unless the step gives it exactly once, as a separate word: a repeat, an
    ``=`` form or an abbreviation of a priced flag could make the sampler use a value the price never saw."""
    if flag in PRICED_FLAGS:
        for word in command:
            name = word.split("=", 1)[0]
            if word.startswith("--") and name != word and any(f.startswith(name) for f in PRICED_FLAGS):
                raise SystemExit(f"refused before anything was rented: {word!r} sets a priced flag with '='")
            if word.startswith("--") and len(word) > 2 and word not in PRICED_FLAGS \
                    and any(f.startswith(word) for f in PRICED_FLAGS):
                raise SystemExit(f"refused before anything was rented: {word!r} abbreviates a priced flag")
    if command[:-1].count(flag) != 1 or command[-1] == flag:
        raise SystemExit(f"refused before anything was rented: a sample step must give {flag} exactly once: {command}")
    return command[command.index(flag) + 1]


def plan_worst_case(steps) -> tuple[float, Decimal]:
    """(seconds, dollars) of a plan's steps at the true worst case: every request it may send at its max_tokens."""
    requests = sum(int(arg(command, "--max-requests")) for _, command in steps)
    max_tokens = max(int(arg(command, "--max-tokens")) for _, command in steps)
    seconds = worst_case_seconds(requests, len(steps), max_tokens)
    return seconds, worst_case_usd(seconds)


def plan_usd(path: Path) -> Decimal:
    return plan_worst_case(load_plan(str(path))[1])[1]


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def hour_of(row: dict) -> datetime.datetime:
    return datetime.datetime.fromisoformat(row["interval_start"]).replace(tzinfo=datetime.UTC)


def floor_hour(t: datetime.datetime) -> datetime.datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def billed(rows: list[dict], app_id: str, launched: datetime.datetime, ended: datetime.datetime,
           now: datetime.datetime) -> tuple[Decimal, bool]:
    """(dollars billed to ``app_id``, whether billing is complete: a row for every hour from the launch hour to the
    end hour, and the end hour over by COLLECTION_MARGIN)."""
    mine = [r for r in rows if r["object_id"] == app_id]
    total = sum((Decimal(str(r["cost"])) for r in mine), Decimal("0"))
    hours, hour = set(map(hour_of, mine)), floor_hour(launched)
    complete = now >= floor_hour(ended) + datetime.timedelta(hours=1) + COLLECTION_MARGIN
    while hour <= floor_hour(ended):
        complete &= hour in hours
        hour += datetime.timedelta(hours=1)
    return total, complete


def billing_rows(report: Path | None, launched: datetime.datetime) -> list[dict]:
    if report is not None:
        return json.loads(report.read_text())
    run = subprocess.run([str(MODAL_CLI), "billing", "report", "--start", f"{launched:%Y-%m-%d}", "-r", "h", "--json"],
                         capture_output=True, text=True)
    if run.returncode != 0:
        raise SystemExit(f"modal billing report failed: {run.stderr.strip()[-400:]}")
    return json.loads(run.stdout)


def minimum_usd(steps: list[dict] | None, gpus: int) -> Decimal | None:
    """The least the run can have cost: the minutes its steps report (each rounded to 0.1, so 0.05 less), on ``gpus``
    H200s at the GPU price alone. None without a step report: then no bill can be checked against it."""
    if not steps:
        return None
    seconds = sum(max(0.0, step["minutes"] - 0.05) * 60 for step in steps)
    return Decimal(str(seconds * gpus * H200_DOLLARS_PER_SECOND)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def sft_charge(spend: dict, ended: datetime.datetime, rows: list[dict], reservation: dict,
               now: datetime.datetime, minimum: Decimal | None) -> tuple[Decimal, bool]:
    """(the charge to settle, whether it is the complete bill); the larger of billed and the upper bound otherwise. A
    bill of $0, or below ``minimum`` (or with no minimum known), is not complete: rows can exist before their cost."""
    launched = datetime.datetime.fromisoformat(reservation["launched_utc"])
    total, complete = billed(rows, reservation["app_id"], launched, ended, now)
    complete = complete and minimum is not None and total > 0 and total >= minimum
    if complete:
        return total, True
    return max(total, Decimal(str(spend["billed_at_most_usd"]))), False


def pair_fits(left: Decimal, plans: list[Path]) -> dict:
    """Each plan's worst case (from its own --max-requests and --max-tokens), the share of each (half of ``left``,
    rounded down), and whether both fit their share."""
    share = (left / 2).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    worst = {str(p): plan_usd(p) for p in plans}
    return {"worst_case_usd": {p: str(v) for p, v in worst.items()}, "share_usd": str(share),
            "fits": all(v <= share for v in worst.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sft-run", required=True, help="the SFT run's stamp (its reservation and G-results folder)")
    ap.add_argument("--report", type=Path, help="a saved `modal billing report -r h --json` (default: call it)")
    ap.add_argument("--settle", action="store_true", help="write the charge into the ledger")
    ap.add_argument("--plans", type=Path, nargs=2, required=True, help="the two eval plans (base, sft)")
    a = ap.parse_args(argv)
    path = budget_ledger.ledger_path()
    reservation = budget_ledger.reservation(path, a.sft_run)
    spend_file = HERE / "G-results" / a.sft_run / "spend.json"
    if not spend_file.is_file():
        raise SystemExit(f"{spend_file} is missing: the SFT run has not finished on this machine")
    spend = json.loads(spend_file.read_text())
    launched = datetime.datetime.fromisoformat(reservation["launched_utc"])
    if "ended_utc" not in spend:  # a file time is no end time: it can predate the launch and settle at $0
        raise SystemExit(f"{spend_file} has no ended_utc; the charge stays as the ledger holds it")
    ended = datetime.datetime.fromisoformat(spend["ended_utc"])
    if a.settle and spend.get("termination") != "returned":
        raise SystemExit(f"{spend_file}: the remote job's end was not confirmed, so the launcher's end time cannot "
                         "say which billing hours are final; settle from Modal's billing by app id")
    if ended < launched:
        raise SystemExit(f"{spend_file} ends at {ended}, before the launch at {launched}; refusing to settle")
    now = utcnow()
    rows = billing_rows(a.report, datetime.datetime.fromisoformat(reservation["launched_utc"]))
    report = HERE / "G-results" / a.sft_run / "report.json"
    # a run that did not record its GPU count is held to one GPU: still a cost it cannot have gone below
    minimum = minimum_usd(json.loads(report.read_text()) if report.is_file() else None, reservation.get("gpus", 1))
    charge, complete = sft_charge(spend, ended, rows, reservation, now, minimum)
    if spend.get("termination") != "returned":  # the run's end is not known: its whole reservation stays held
        so_far = billed(rows, reservation["app_id"], launched, ended, now)[0]  # or more, if billed past it already
        charge, complete = max(Decimal(reservation["cap_usd"]), so_far), False
    if a.settle and not complete:
        raise SystemExit(f"billing is not final (every hour's row, the end hour plus {COLLECTION_MARGIN} past, and a "
                         f"total of at least the run's minimum ${minimum}); the ledger is unchanged")
    if a.settle:
        left = budget_ledger.settle(path, a.sft_run, charge)
    else:  # what settling would leave, the ledger unchanged
        ledger = json.loads(path.read_text())
        for r in ledger["reservations"]:
            if r["run"] == a.sft_run:
                r["charged_usd"] = str(charge)
        left = budget_ledger.ceiling(ledger) - budget_ledger.committed(ledger)
    fit = pair_fits(left, a.plans)
    print(json.dumps({"sft_charge_usd": str(charge), "billing_complete": complete, "left_usd": str(left), **fit},
                     indent=1))
    print("both evals fit at the worst case" if fit["fits"] else "the pair does not fit at the worst case")
    return 0 if fit["fits"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
