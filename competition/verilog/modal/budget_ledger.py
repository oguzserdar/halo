"""The night's one budget: a JSON ledger every paid launcher reserves its cap in before it rents anything.

    {"ceiling_usd": "40.00", "ceiling_source": "owner, 5 Dec: Modal credit balance", "reservations": [{"run": stamp, "kind": "sft" | "eval", "cap_usd": "9.00",
                                          "charged_usd": null | "4.10", "app_id": ..., "launched_utc": ...}]}

A reservation counts its cap until eval_budget.py settles it with what Modal billed (or the launcher's own upper
bound while billing is incomplete); a reservation that would take the committed total past the ceiling is refused.
The ceiling is ceiling_usd, the credit balance the owner states (set with `python3 budget_ledger.py --set-ceiling
<usd> --source <who and when>`), or the older fixed total_usd. Every reservation in the ledger counts against it,
including runs made before the balance was read, so a balance that already excludes them is counted twice: the
ceiling errs low, never high. The ledger is changed under an exclusive lock and replaced atomically, so two launchers
never both take the last dollars.
"""

import argparse
import fcntl
import json
import os
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

LEDGER_ENV = "HALO_BUDGET_LEDGER"


def ledger_path() -> Path:
    """The ledger named by HALO_BUDGET_LEDGER; SystemExit if unset or missing (it is created for the night by hand)."""
    path = os.environ.get(LEDGER_ENV)
    if not path or not Path(path).is_file():
        raise SystemExit(f"set {LEDGER_ENV} to the night's budget ledger (an existing file); nothing is rented without it")
    return Path(path)


@contextmanager
def locked(path: Path):
    """The ledger's content for the block; written back atomically and synced when the block ends without error."""
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = json.loads(path.read_text())
        yield ledger
        tmp = Path(str(path) + ".tmp")
        with open(tmp, "w") as f:
            f.write(json.dumps(ledger, indent=1) + "\n")
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)


def ceiling(ledger: dict) -> Decimal:
    """The most the ledger may commit: ceiling_usd (with its source) or the older total_usd."""
    if "ceiling_usd" in ledger:
        if not str(ledger.get("ceiling_source", "")).strip():
            raise SystemExit("the ledger's ceiling_usd has no ceiling_source; nothing is reserved")
        return Decimal(ledger["ceiling_usd"])
    return Decimal(ledger["total_usd"])


def set_ceiling(path: Path, usd: Decimal, source: str) -> Decimal:
    """Set the ledger's ceiling to the owner's stated credit balance; returns what is left under it."""
    if not usd.is_finite() or usd < 0 or not source.strip():
        raise SystemExit("the ceiling is a non-negative number of dollars with its source")
    with locked(path) as ledger:
        ledger.pop("total_usd", None)
        ledger.update(ceiling_usd=str(usd), ceiling_source=source.strip())
        return usd - committed(ledger)


def committed(ledger: dict) -> Decimal:
    """Dollars the ledger has committed: each reservation's settled charge, or its cap while unsettled."""
    return sum((Decimal(r["charged_usd"] if r.get("charged_usd") is not None else r["cap_usd"])
                for r in ledger["reservations"]), Decimal("0"))


def reserve(path: Path, run: str, kind: str, cap: Decimal, **record) -> Decimal:
    """Reserve ``cap`` for ``run``; returns what is left after it. SystemExit if the run is already in the ledger or
    the reservation would take the committed total past the ceiling."""
    return reserve_all(path, [(run, kind, cap, record)])


def reserve_all(path: Path, entries: list[tuple[str, str, Decimal, dict]]) -> Decimal:
    """Reserve every (run, kind, cap, record) at once, or none of them; returns what is left after them. SystemExit if
    a run is already in the ledger or the caps together would take the committed total past the ceiling."""
    for run, _, cap, _ in entries:
        if not (isinstance(cap, Decimal) and cap.is_finite() and cap > 0):
            raise SystemExit(f"refused: the reservation for {run} must be a positive, finite Decimal; got {cap!r}")
    with locked(path) as ledger:
        for run, _, _, _ in entries:
            if any(r["run"] == run for r in ledger["reservations"]):
                raise SystemExit(f"{run} already holds a reservation in {path}")
        caps = sum((cap for _, _, cap, _ in entries), Decimal("0"))
        left = ceiling(ledger) - committed(ledger) - caps
        if left < 0:
            raise SystemExit(f"refused before anything was rented: ${caps} for {', '.join(e[0] for e in entries)} would "
                             f"pass the ${ceiling(ledger)} budget in {path} "
                             f"(${ceiling(ledger) - committed(ledger)} left)")
        for run, kind, cap, record in entries:
            ledger["reservations"].append({"run": run, "kind": kind, "cap_usd": str(cap), "charged_usd": None,
                                           **record})
    return left


def reserve_approved(path: Path, run: str, kind: str, cap: Decimal, approval: str, limit: Decimal,
                     single: bool = False, **record) -> Decimal:
    """``reserve`` under a one-off owner approval ``approval`` worth ``limit`` in all: refused while an earlier
    reservation under it is unsettled, or when what those settled for plus ``cap`` passes ``limit``; with ``single``,
    refused after any earlier reservation under it that was not released (one job only). Returns what is left of the
    ledger."""
    if not (isinstance(cap, Decimal) and cap.is_finite() and cap > 0):
        raise SystemExit(f"refused: the reservation for {run} must be a positive, finite Decimal; got {cap!r}")
    with locked(path) as ledger:
        earlier = [r for r in ledger["reservations"] if r.get("approval") == approval]
        if single and any(r.get("charged_basis") != "released" for r in earlier):
            raise SystemExit(f"refused before anything was rented: the approval ({approval}) is for one job only, "
                             f"used once by {[r['run'] for r in earlier]}")
        if any(r.get("charged_usd") is None for r in earlier):
            raise SystemExit(f"refused before anything was rented: an earlier run under the approval ({approval}) is "
                             "not settled; settle or release it first")
        used = sum((Decimal(r["charged_usd"]) for r in earlier), Decimal("0"))
        if used + cap > limit:
            raise SystemExit(f"refused before anything was rented: ${cap} more under the approval ({approval}) would "
                             f"pass its ${limit} (${used} spent under it)")
        if any(r["run"] == run for r in ledger["reservations"]):
            raise SystemExit(f"{run} already holds a reservation in {path}")
        left = ceiling(ledger) - committed(ledger) - cap
        if left < 0:
            raise SystemExit(f"refused before anything was rented: ${cap} for {run} would pass the "
                             f"${ceiling(ledger)} budget in {path} (${ceiling(ledger) - committed(ledger)} left)")
        ledger["reservations"].append({"run": run, "kind": kind, "cap_usd": str(cap), "charged_usd": None,
                                       "approval": approval, **record})
    return left


def claim(path: Path, run: str, kind: str, cap: Decimal, **fields) -> None:
    """Mark ``run``'s reservation used by one launch, recording ``fields``. SystemExit unless it exists with this kind
    and exactly this cap and was not claimed before: a reservation pays for one launch only."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match or match[0]["kind"] != kind or Decimal(match[0]["cap_usd"]) != cap:
            raise SystemExit(f"refused before anything was rented: {path} holds no {kind} reservation {run} of ${cap}")
        if match[0].get("claimed_by"):
            raise SystemExit(f"refused before anything was rented: reservation {run} was already used by "
                             f"{match[0]['claimed_by']}")
        if match[0].get("charged_basis") == "released":
            raise SystemExit(f"refused before anything was rented: reservation {run} was released "
                             f"({match[0].get('released')}); reserve again")
        match[0].update(fields)


def settle(path: Path, run: str, charged: Decimal) -> Decimal:
    """Replace ``run``'s cap by what it was charged; returns what the ledger has left. SystemExit if the run holds no
    reservation or the charge exceeds its cap (the overrun is reported, never hidden)."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match:
            raise SystemExit(f"{run} holds no reservation in {path}")
        match[0]["charged_usd"] = str(charged)
        match[0]["charged_basis"] = "billed"
        left = ceiling(ledger) - committed(ledger)
    if charged > Decimal(match[0]["cap_usd"]):
        raise SystemExit(f"{run} was charged ${charged}, more than its ${match[0]['cap_usd']} cap; recorded as charged")
    return left


def hold(path: Path, run: str, bound: Decimal, **evidence) -> Decimal:
    """Charge a finished ``run`` its own upper bound until its bill is final (charged_basis "upper_bound", with
    ``evidence``); returns what the ledger has left. SystemExit if it holds no reservation or is already charged. A
    bound above the cap is recorded and reported, never hidden."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match:
            raise SystemExit(f"{run} holds no reservation in {path}")
        if match[0].get("charged_usd") is not None:
            raise SystemExit(f"{run} is already charged ${match[0]['charged_usd']}")
        match[0].update(charged_usd=str(bound), charged_basis="upper_bound", hold_evidence=evidence)
        left = ceiling(ledger) - committed(ledger)
    if bound > Decimal(match[0]["cap_usd"]):
        raise SystemExit(f"{run}'s upper bound ${bound} is more than its ${match[0]['cap_usd']} cap; recorded")
    return left


def release(path: Path, run: str, reason: str) -> Decimal:
    """Release ``run``'s reservation for a launch that rented nothing: charged $0 with ``reason``; returns what the
    ledger has left. SystemExit if it holds no reservation, was claimed by a launch (something may have been rented)
    or is already charged."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match:
            raise SystemExit(f"{run} holds no reservation in {path}")
        if match[0].get("claimed_by") or match[0].get("charged_usd") is not None:
            raise SystemExit(f"{run} was claimed or charged; only an unused reservation is released")
        match[0].update(charged_usd="0", charged_basis="released", released=reason)
        return ceiling(ledger) - committed(ledger)


def release_failed_start(path: Path, run: str, stamp: str, reason: str) -> Decimal:
    """Release ``run``'s reservation at $0 after the launch ``stamp`` that claimed it got no sandbox (Modal refused
    it for capacity and none of the launch's sandboxes is left): charged $0 with ``reason``; returns what the ledger
    has left. SystemExit unless ``stamp`` claimed it, nothing charged it and no end was recorded on it (a recorded
    end means a sandbox ran)."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match or match[0].get("claimed_by") != stamp:
            raise SystemExit(f"{run} was not claimed by {stamp}; not released")
        if match[0].get("kind") != "eval":  # an SFT claim may be a running GPU job, and its approval single use
            raise SystemExit(f"{run} is a {match[0].get('kind')} reservation; only an eval launch's is released here")
        if match[0].get("charged_usd") is not None or match[0].get("ended_utc"):
            raise SystemExit(f"{run} was charged or recorded an end; not released")
        match[0].update(charged_usd="0", charged_basis="released", released=reason)
        return ceiling(ledger) - committed(ledger)


def release_unclaimed(path: Path, reasons: dict[str, str]) -> list[str]:
    """In one locked step, release (charged $0, with its reason) every run of ``reasons`` whose reservation no launch
    claimed and nobody charged; claimed, charged or missing runs are skipped, never an error. Returns the runs
    released."""
    released = []
    with locked(path) as ledger:
        for entry in ledger["reservations"]:
            run = entry["run"]
            if run in reasons and not entry.get("claimed_by") and entry.get("charged_usd") is None:
                entry.update(charged_usd="0", charged_basis="released", released=reasons[run])
                released.append(run)
    return released


def annotate(path: Path, run: str, **fields) -> None:
    """Add ``fields`` (an app id once the app exists) to ``run``'s reservation."""
    with locked(path) as ledger:
        match = [r for r in ledger["reservations"] if r["run"] == run]
        if not match:
            raise SystemExit(f"{run} holds no reservation in {path}")
        match[0].update(fields)


def reservation(path: Path, run: str) -> dict:
    found = [r for r in json.loads(path.read_text())["reservations"] if r["run"] == run]
    if not found:
        raise SystemExit(f"{run} holds no reservation in {path}")
    return found[0]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="set the ledger's ceiling to the owner's stated credit balance")
    ap.add_argument("--set-ceiling", type=Decimal, required=True)
    ap.add_argument("--source", required=True, help="who stated the balance, and when")
    a = ap.parse_args(argv)
    print(f"ceiling ${a.set_ceiling}; ${set_ceiling(ledger_path(), a.set_ceiling, a.source)} left under it")


if __name__ == "__main__":
    main()
