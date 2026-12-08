"""Launch the base and SFT evals as one pair: both shares are reserved together before either starts.

    HALO_BUDGET_LEDGER=budget-2026-12-05.json HALO_RUNS_LOG=<RUNS.jsonl> E_SRC=<export> \
        python3 eval_pair.py <base plan> <sft plan> <cap per eval>
    ... python3 eval_pair.py --single <plan> [<plan> ... with --like] <cap> [--like <reference plan>]
    ... python3 eval_pair.py --shards <shard plan> [<shard plan> ...] <cap per shard>

--single launches one sampling plan alone (step F, or a later SFT's eval when its counterpart is already scored);
with --like it must run the same steps as the reference plan apart from the model, as a pair would, and several plans
may be given (each like the reference: the SFT v2 epoch evals), all reserved in one write and run in parallel. --shards launches
the shard plans make_f_plan.py writes, all in parallel: the plans must be the complete set, shards 0..M-1 of one M,
each one step naming the same --task-ids (or none), so together they sample exactly that subset once; each plan's
worst case must fit the cap, and every shard's cap is reserved in one ledger write.

Every plan's local preflight (the sampler's gate with --check-only, isolation, served context and early-stop rule,
against the export E_SRC) runs before anything is reserved, so a refused plan never holds funds. After the launches
end, or if starting them fails, a reservation no launch claimed (nothing was rented) is released in the ledger at $0
with the reason; a released reservation can no longer be claimed.

Refused before anything is reserved or rented unless the two plans run the same steps (only the served model, its
revision, the step labels and the output names may differ) and each plan's worst case (every request at its own
max_tokens) fits the cap. Both caps are then reserved in one ledger write, or neither; past the ledger's total the
pair is refused. Each modal_sample.py launch claims its own reservation (HALO_RESERVATION) and runs in parallel.
"""

import argparse
import os
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import budget_ledger
import eval_budget
from paid_preflight import verify_isolation, verify_steps
from sample_job import EARLY_STOP_EXIT, load_plan, plan_early_stop, plan_max_model_len

HERE = Path(__file__).parent
MODEL_FIELDS = ("--model", "--model-revision", "--out", "--stop-file")  # values allowed to differ between the plans


def same_steps(base_steps, sft_steps) -> None:
    """SystemExit unless both plans run the same steps apart from MODEL_FIELDS and the labels."""
    def settings(command):
        return [None if i and command[i - 1] in MODEL_FIELDS else word for i, word in enumerate(command)]
    if len(base_steps) != len(sft_steps) or any(settings(a) != settings(b)
                                                for (_, a), (_, b) in zip(base_steps, sft_steps)):
        raise SystemExit("refused before anything was rented: the two plans differ in more than the model")


def flag_value(command: list[str], name: str) -> str | None:
    return command[command.index(name) + 1] if command.count(name) == 1 else None


def verify_shards(steps) -> None:
    """SystemExit unless the plans are the complete shard set of one subset: each one step with one --shard I/M,
    together I = 0..M-1 of one M (so M plans, M >= 2), all naming the same --task-ids (or none)."""
    shards, subsets = [], set()
    for plan_steps in steps:
        shard = [flag_value(c, "--shard") for _, c in plan_steps]
        if len(plan_steps) != 1 or shard[0] is None:
            raise SystemExit("refused before anything was rented: a shard plan is one step with one --shard I/M")
        shards.append(shard[0])
        subsets.add(flag_value(plan_steps[0][1], "--task-ids"))
    count = len(steps)
    if count < 2 or sorted(shards) != sorted(f"{i}/{count}" for i in range(count)):
        raise SystemExit(f"refused before anything was rented: --shards needs every shard 0..M-1 of one M, each once "
                         f"(M >= 2); got {shards}")
    if len(subsets) != 1:
        raise SystemExit("refused before anything was rented: the shards name different --task-ids, so together they "
                         "would not sample the recorded subset exactly once")


def preflight(plan: Path, steps) -> None:
    """The launcher's local checks for ``plan`` against the export E_SRC: isolation, the sampler's gate on every step
    (--check-only), the served context and the early-stop rule; SystemExit on any refusal."""
    if not os.environ.get("E_SRC"):
        raise SystemExit("refused before anything was rented: set E_SRC to the export the jobs will run")
    export = Path(os.environ["E_SRC"])
    verify_isolation(export)
    verify_steps(export, steps)
    plan_max_model_len(str(plan), steps, export)
    plan_early_stop(str(plan))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--single", action="store_true", help="launch one plan alone")
    ap.add_argument("--like", type=Path, help="with --single: the plan it must match apart from the model")
    ap.add_argument("--shards", action="store_true", help="launch shard plans in parallel")
    ap.add_argument("args", nargs="+", help="<base plan> <sft plan> <cap>, or with --single <plan> <cap>")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    several = a.single and a.like is not None
    if (a.single and a.shards) or (a.like and not a.single) or \
            (len(a.args) < 2 if a.shards or several else len(a.args) != (2 if a.single else 3)):
        raise SystemExit(__doc__)
    plans, cap = [Path(p) for p in a.args[:-1]], Decimal(a.args[-1])
    if not cap.is_finite() or cap <= 0:
        raise SystemExit("the cap per eval must be a positive number of dollars")
    steps = [load_plan(str(plan))[1] for plan in plans]
    if a.shards:
        verify_shards(steps)
    elif a.like:
        reference = load_plan(str(a.like))[1]
        for plan_steps in steps:
            same_steps(reference, plan_steps)
    elif len(steps) == 2:
        same_steps(*steps)
    for plan in plans:
        worst = eval_budget.plan_usd(plan)
        if worst > cap:
            raise SystemExit(f"refused before anything was rented: {plan} costs up to ${worst} at the worst case, "
                             f"more than the ${cap} cap per eval")
    for plan, plan_steps in zip(plans, steps):  # before any reservation: a refused plan holds nothing
        preflight(plan, plan_steps)
    pair = uuid.uuid4().hex[:8]
    runs = ([f"shards-{pair}-{i}" for i in range(len(plans))] if a.shards
            else [f"single-{pair}" + (f"-{i}" if len(plans) > 1 else "") for i in range(len(plans))] if a.single
            else [f"pair-{pair}-{name}" for name in ("base", "sft")])
    budget_ledger.reserve_all(budget_ledger.ledger_path(),
                              [(run, "eval", cap, {"pair": pair, "plan": str(plan)}) for run, plan in zip(runs, plans)])
    ledger, codes = budget_ledger.ledger_path(), {}
    try:
        jobs = {run: subprocess.Popen([sys.executable, str(HERE / "modal_sample.py"), str(plan), str(cap)],
                                      env={**os.environ, "HALO_RESERVATION": run}) for run, plan in zip(runs, plans)}
        codes = {run: job.wait() for run, job in jobs.items()}
    finally:  # even when a launch could not start: a launch claims before renting, so unclaimed rented nothing
        reasons = {run: f"launch {f'exit {codes[run]}' if run in codes else 'did not finish'} before renting anything"
                   for run in runs}
        for run in budget_ledger.release_unclaimed(ledger, reasons):  # one locked step: a late claim is skipped
            print(f"{run}: released ({reasons[run]})", flush=True)
    codes = [codes[run] for run in runs]
    print(f"pair {pair}: exit codes {codes}", flush=True)
    for run, code in zip(runs, codes):
        if code == EARLY_STOP_EXIT:
            print(f"{run}: stopped early by its plan's stop_if_length_share rule (a stop, not a failure)", flush=True)
    if set(codes) == {0}:
        return 0
    return EARLY_STOP_EXIT if set(codes) <= {0, EARLY_STOP_EXIT} else 1


if __name__ == "__main__":
    raise SystemExit(main())
