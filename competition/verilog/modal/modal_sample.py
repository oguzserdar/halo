"""Sampling jobs on Lightning (base rerun, step F): one sandbox serves the model once and runs every step of a plan.

`~/.modal-venv/bin/python modal_sample.py <plan.json> <dollar cap>`  (2 x H100 forced, 8 CPUs, 48 GiB)

The work runs in a Modal Sandbox, not a Modal Function: Halo's vLLM image sets its own PYTHONPATH and entrypoint, which
break Modal's in-container runtime, while a sandbox just runs `python3 e_job.py` on the image's own interpreter. A
sandbox runs once: it has no retries and no restarts, so a startup failure ends it. The launcher also stops it the
moment the job reports a stop, and when its runtime reaches the dollars left under the owner's cap. The time
limit is high on purpose: Modal bills seconds of runtime, and a limit that fires throws the paid run away. Answers land on the volume `halo-chip-e`.
Nothing is created on Modal unless, on this machine, the isolation report in E_SRC passes for every registered set and
every plan step passes its own gate with --check-only (paid_preflight.py).
"""

import datetime
import json
import math
import os
import secrets
import subprocess
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path

import budget_ledger
import eval_budget
import modal
from eval_budget import arg
from paid_preflight import attest_committed, verify_isolation, verify_new_destination, verify_on_volume, verify_steps
from sample_job import EARLY_STOP_EXIT, TRAINED_ROOT, load_plan, plan_early_stop, plan_max_model_len, verify_plan

E_SRC = Path(os.environ["E_SRC"])  # a clean export of competition/verilog at the frozen commit
sys.path.insert(0, str(E_SRC))
from eval import runlog  # noqa: E402
from tasksets import load_taskset  # noqa: E402

PLAN = Path(sys.argv[1])
HERE = Path(__file__).parent
MAX_CAP_USD = 15.0  # no sampling job is approved above this; the caller passes what is left under the owner's cap
TRAINING_VOLUME = "halo-chip-g"  # modal_G's volume: a trained export is read from it
DOLLARS_PER_SECOND = eval_budget.SANDBOX_DOLLARS_PER_SECOND
USED_FOR = {"items/dev-0b63d4ba": "debug", "items/val-seed4": "val", "items/eval-seed5": "official"}  # how RUNS.jsonl files a launch on each set

image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:vllm-0.32.0")
    .entrypoint([])  # the image's entrypoint is `vllm`, which would take the sandbox command as its arguments
    .add_local_dir(E_SRC, "/verilog")
    .add_local_file(HERE / "sample_job.py", "/job/sample_job.py")
    .add_local_file(HERE / "paid_preflight.py", "/job/paid_preflight.py")
    .add_local_file(PLAN, "/job/plan.json")
)


def launch_entries(serve, steps, budget: Decimal) -> list[dict]:
    """One RUNS.jsonl entry per step, built before the reservation so nothing after it can fail on a bad step."""
    return [dict(used_for=USED_FOR.get(arg(command, "--tasks"), "debug"), model=serve.served_name,
                 model_revision=serve.revision, task_set_digest=load_taskset(arg(command, "--tasks")).digest,
                 seeds=[int(arg(command, "--seed"))], max_tokens=int(arg(command, "--max-tokens")),
                 output=Path(arg(command, "--out")).name,
                 headline={"status": "launched", "step": label, "cap_usd": str(budget)}) for label, command in steps]


STAMP_TAG = "halo_stamp"  # every sandbox carries its launch's stamp, so a launch can find its own sandboxes


def after_capacity_refusal(app, ledger: Path, reservation: str, stamp: str, refused: Exception) -> str:
    """After Sandbox.create raised ResourceExhaustedError (modal 1.7: the sandbox was never scheduled within the
    scheduling timeout and modal terminated it, logging a failed terminate only at debug level): list the launch's
    unfinished sandboxes by its stamp tag. None left: release the claim at $0. One left (the terminate failed):
    terminate and wait for it, record the end and keep the cap, for ledger_hold. Listing fails: keep the cap. Returns
    the message to exit with."""
    try:
        left = list(modal.Sandbox.list(app_id=app.app_id, tags={STAMP_TAG: stamp}))
    except Exception as failed:  # unknown whether a sandbox runs: the cap stays reserved
        return (f"no sandbox for {stamp} ({refused}); listing its sandboxes failed ({failed}), so the reservation "
                f"{reservation} stays at its cap: check the app and hold or release it by hand")
    if left:
        for sandbox in left:
            sandbox.terminate()
            sandbox.wait(raise_on_termination=False)
        budget_ledger.annotate(ledger, reservation, ended_utc=datetime.datetime.now(datetime.UTC).isoformat())
        return (f"{stamp}: modal refused the sandbox ({refused}) but {len(left)} of its sandboxes was still running; "
                f"terminated, end recorded, the reservation {reservation} stays at its cap: hold it (ledger_hold.py)")
    reason = f"Sandbox.create refused ({refused}); no sandbox of {stamp} was left running"
    left_usd = budget_ledger.release_failed_start(ledger, reservation, stamp, reason)
    return f"{stamp}: {reason}; the reservation {reservation} was released at $0 (${left_usd} left): launch again"


def main() -> None:
    launched = time.time()  # the one budget clock: local checks, image build, startup and the job all count
    budget = float(sys.argv[2])  # read before any sandbox exists, so a bad argument costs nothing
    if not math.isfinite(budget) or not 0 < budget <= MAX_CAP_USD:
        raise SystemExit(f"the cap must be a positive number of dollars, at most ${MAX_CAP_USD}")
    serve, steps = load_plan(str(PLAN))
    verify_plan(serve, steps)  # every check below runs before anything is created on Modal
    plan_max_model_len(str(PLAN), steps, E_SRC)  # the served context must hold every prompt and its answer
    plan_early_stop(str(PLAN))
    if serve.trained:  # the export the training job left on its volume, served read from there
        verify_on_volume(TRAINING_VOLUME, serve.model[len(TRAINED_ROOT):])
    if os.environ.get("E_REPO"):  # the git checkout E_SRC was exported from: official and general steps need it
        attest_committed(Path(os.environ["E_REPO"]), E_SRC)
    runs_log = os.environ.get("HALO_RUNS_LOG", "")
    if not Path(runs_log).is_file():
        raise SystemExit("refused before anything was rented: set HALO_RUNS_LOG to the RUNS.jsonl that records each "
                         "launch (an existing file)")
    ledger = budget_ledger.ledger_path()
    reservation = os.environ.get("HALO_RESERVATION")  # eval_pair.py reserves both evals and names each one's share
    if not reservation:
        raise SystemExit("refused before anything was rented: an eval launches only under a reservation eval_pair.py "
                         "made for the pair (HALO_RESERVATION)")
    worst_seconds, worst_usd = eval_budget.plan_worst_case(steps)
    if worst_usd > Decimal(sys.argv[2]):
        raise SystemExit(f"refused before anything was rented: at the worst case (every request at max_tokens) the plan "
                         f"costs ${worst_usd}, more than its ${budget} cap; sample fewer answers (make_eval_plan --n 1)")
    entries = launch_entries(serve, steps, Decimal(sys.argv[2]))
    verify_isolation(E_SRC)
    verify_steps(E_SRC, steps)
    cap_seconds = budget / DOLLARS_PER_SECOND
    deadline = launched + cap_seconds
    stamp = f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    dest = HERE / "sample-results"
    verify_new_destination(dest / stamp)
    # the worst case allows PREFLIGHT_S for the checks above; if they took longer, the rest no longer fits the cap
    if deadline - time.time() < worst_seconds - eval_budget.PREFLIGHT_S:
        raise SystemExit(f"refused before anything was rented: the checks took more than {eval_budget.PREFLIGHT_S} s "
                         f"of the cap's time, so the worst case no longer fits it")
    budget_ledger.claim(ledger, reservation, "eval", Decimal(sys.argv[2]), claimed_by=stamp, plan=str(PLAN),
                        launched_utc=datetime.datetime.fromtimestamp(launched, datetime.UTC).isoformat())
    for entry in entries:  # one line per step at launch, so a paid attempt is on record even if never scored
        entry["headline"]["stamp"] = stamp
        runlog.append(**{**entry, "output": f"halo-chip-e:{stamp}/{entry['output']}"})
    app = modal.App.lookup("halo-chip-e", create_if_missing=True)
    volume = modal.Volume.from_name("halo-chip-e", create_if_missing=True)
    volumes = {"/out": volume}
    if serve.trained:
        volumes[TRAINED_ROOT.rstrip("/")] = modal.Volume.from_name(TRAINING_VOLUME)
    try:
        sb = modal.Sandbox.create(
            "bash", "-c",
            f"cd /verilog && exec /usr/bin/python3 -u /job/sample_job.py /out/{stamp} /job/plan.json {deadline:.0f}",
            app=app, image=image, gpu="H100!:2", tags={STAMP_TAG: stamp},
            # (request, limit) at the priced values, and Modal's own timeout at the cap: nothing bills past the price
            cpu=(eval_budget.SANDBOX_CPUS, eval_budget.SANDBOX_CPUS),
            memory=(eval_budget.SANDBOX_MEMORY_MIB, eval_budget.SANDBOX_MEMORY_MIB),
            timeout=max(1, int(deadline - time.time())), volumes=volumes,
        )
    except modal.exception.ResourceExhaustedError as refused:
        raise SystemExit(after_capacity_refusal(app, ledger, reservation, stamp, refused)) from None
    print(f"sandbox {sb.object_id} stamp {stamp}; cap ${budget:.2f} = {cap_seconds / 60:.1f} min", flush=True)

    def stop_at_cap() -> None:
        if sb.poll() is None:  # a sandbox that has just exited keeps its own exit code
            print("dollar cap reached: terminating the sandbox", flush=True)
            sb.terminate()

    watchdog = threading.Timer(max(0.0, deadline - time.time()), stop_at_cap)
    watchdog.daemon = True
    watchdog.start()
    try:
        stopped = False
        for line in sb.stdout:
            print(line, end="", flush=True)
            if line.startswith("REPORT ") and json.loads(line[7:]).get("stopped"):
                print("job reported a stop: terminating the sandbox", flush=True)
                stopped = True
                break
        if not stopped:  # the job ends on its own: its exit code, not a teardown's 137 (the cap timer still runs)
            sb.wait(raise_on_termination=False)
    finally:
        watchdog.cancel()
        if sb.poll() is None:  # still running: a reported stop, the cap or an interruption
            sb.terminate()
            sb.wait(raise_on_termination=False)
        # the sandbox has ended: ledger_hold.py bounds this run's cost from its launch to now
        budget_ledger.annotate(ledger, reservation, ended_utc=datetime.datetime.now(datetime.UTC).isoformat())
        print("stderr tail:", sb.stderr.read()[-3000:], flush=True)
        print("returncode", sb.returncode, flush=True)
    dest.mkdir(exist_ok=True)
    got = subprocess.run([str(Path.home() / ".modal-venv/bin/modal"), "volume", "get", "halo-chip-e", stamp,
                          str(dest)], check=False)
    if got.returncode != 0:
        raise SystemExit(f"download of {stamp} failed (exit {got.returncode}); the answers stay on the volume "
                         f"halo-chip-e under {stamp}: fetch them again, do not rerun the job")
    print(dest / stamp)
    if sb.returncode == EARLY_STOP_EXIT:
        print(f"stopped early by the plan's stop_if_length_share rule (a stop, not a failure; the run is incomplete); "
              f"see {dest / stamp}/report.json", flush=True)
        raise SystemExit(EARLY_STOP_EXIT)
    if sb.returncode != 0:
        raise SystemExit(f"the job did not finish every step (exit {sb.returncode}); see {dest / stamp}/report.json")


if __name__ == "__main__":
    main()
