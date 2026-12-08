"""Hold a finished paid run at its own upper bound in the budget ledger until Modal's bill is final.

    HALO_BUDGET_LEDGER=budget-2026-12-05.json python3 ledger_hold.py <run>... --billed-so-far <usd> [--apply]
        [--ended-utc <iso> --evidence <text> (once per run, in order)]

The bound is every second from the reservation's launch to the run's end at the launcher's published rate, rounded up
to the cent: an eval (a modal_sample sandbox) at eval_budget.SANDBOX_DOLLARS_PER_SECOND, ended at the ended_utc the
launcher recorded on the reservation after the sandbox was waited for; a training run (modal_G) at the bound its
spend.json carries, which needs that file's ended_utc. For an eval that ended before launchers recorded their end,
--ended-utc gives a time known to be after the sandbox ended (for example the downloaded files' time) and --evidence
says where it comes from. Refused for a run already charged, an end before the launch, or bounds whose sum is below
what Modal has billed so far for these runs together (a billing row can cover several runs of one app). Without --apply it prints the bound and what the ledger would have left, and changes nothing.
"""

import argparse
import datetime
import json
import math
from decimal import Decimal
from pathlib import Path

import budget_ledger
import eval_budget

HERE = Path(__file__).parent


def ceil_cents(dollars: float) -> Decimal:
    return (Decimal(math.ceil(round(dollars * 100, 6))) / 100).quantize(Decimal("0.01"))


def upper_bound(reservation: dict, ended_utc: str | None, evidence: str | None) -> tuple[Decimal, dict]:
    """(the run's upper bound, the evidence recorded with it); SystemExit when the run's end is not known."""
    launched = datetime.datetime.fromisoformat(reservation["launched_utc"])
    if reservation["kind"] == "sft":
        spend_file = HERE / "G-results" / reservation["run"] / "spend.json"
        spend = json.loads(spend_file.read_text()) if spend_file.is_file() else {}
        if "ended_utc" not in spend:
            raise SystemExit(f"{spend_file} has no ended_utc: the run's end is not known")
        if spend.get("termination") != "returned":  # absent (an older launcher) is not confirmed either
            raise SystemExit(f"{spend_file}: the remote job's end was not confirmed (lost call or older launcher); "
                             "settle it from Modal's billing, not from the launcher's clock")
        if datetime.datetime.fromisoformat(spend["ended_utc"]) < launched:
            raise SystemExit(f"{spend_file} ends before the launch")
        return ceil_cents(spend["billed_at_most_usd"]), {"source": str(spend_file), "ended_utc": spend["ended_utc"]}
    if not reservation.get("claimed_by"):
        raise SystemExit(f"{reservation['run']} was never claimed by a launch")
    if reservation.get("ended_utc"):
        ended, evidence = reservation["ended_utc"], "recorded by modal_sample after the sandbox was waited for"
    elif ended_utc and evidence:
        ended = ended_utc
    else:
        raise SystemExit(f"{reservation['run']} has no recorded end: give --ended-utc and --evidence")
    seconds = (datetime.datetime.fromisoformat(ended) - launched).total_seconds()
    if seconds < 0:
        raise SystemExit(f"{reservation['run']} ends at {ended}, before its launch at {launched}")
    return (ceil_cents(seconds * eval_budget.SANDBOX_DOLLARS_PER_SECOND),
            {"ended_utc": ended, "seconds": round(seconds, 1), "evidence": evidence})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--billed-so-far", type=Decimal, required=True,
                    help="what Modal's billing report shows for these runs together so far (0 if none)")
    ap.add_argument("--ended-utc", action="append", default=[])
    ap.add_argument("--evidence", action="append", default=[])
    ap.add_argument("--apply", action="store_true", help="write the holds into the ledger")
    a = ap.parse_args(argv)
    if len(a.ended_utc) != len(a.evidence) or len(a.ended_utc) not in (0, len(a.runs)):
        raise SystemExit("give --ended-utc and --evidence once per run, or not at all")
    path = budget_ledger.ledger_path()
    holds = []
    for i, run in enumerate(a.runs):
        reservation = budget_ledger.reservation(path, run)
        if reservation.get("charged_usd") is not None:
            raise SystemExit(f"{run} is already charged ${reservation['charged_usd']}")
        given = (a.ended_utc[i], a.evidence[i]) if a.ended_utc else (None, None)
        holds.append((run, reservation, *upper_bound(reservation, *given)))
    total = sum((bound for _, _, bound, _ in holds), Decimal("0"))
    if total < a.billed_so_far:
        raise SystemExit(f"the upper bounds sum to ${total}, below the ${a.billed_so_far} billed so far: a bound is "
                         f"wrong; nothing is changed")
    if a.apply:
        for run, _, bound, evidence in holds:
            left = budget_ledger.hold(path, run, bound, **evidence)
    else:
        ledger = json.loads(path.read_text())
        left = budget_ledger.ceiling(ledger) - budget_ledger.committed(ledger) + sum(
            (Decimal(r["cap_usd"]) - bound for _, r, bound, _ in holds), Decimal("0"))
    print(json.dumps({"holds": [{"run": run, "upper_bound_usd": str(bound), **evidence}
                                for run, _, bound, evidence in holds],
                      "billed_so_far_usd": str(a.billed_so_far), "applied": a.apply, "left_usd": str(left)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
