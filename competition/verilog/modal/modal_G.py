"""Step G (training) on Modal: one container on G_GPUS H200s runs every step of a plan in order, inside Halo's Hopper
image.

`G_GPUS=<n> G_SRC=<export> ~/.modal-venv/bin/python modal_G.py <plan.json> <dollar cap>`

The plan is a JSON object {"steps": [[label, command], ...], "deliver": [path, ...]}. The first step is the render
gate (label "render-gate", running competition/verilog/check_render_tokens.py); a plan without it is refused. Each
command runs as `bash -o pipefail -c` from the Halo export at /halo, and "{run}" in it is this run's directory on the
volume, the only place outputs survive. "deliver" lists paths under {run} (the adapters) that are downloaded to
chip/G-results/<stamp>/ at the end, with report.json. Labels are distinct file names.

Nothing is created on Modal unless G_GPUS is set to 1..8, the cap is a finite positive number of dollars no larger
than APPROVED_CAP_USD, the export's isolation report passes for every registered set and the destination does not
exist yet. The budget is one clock from launch: the GPU function gets a deadline (epoch seconds) that bounds its own
isolation check, every step and every volume commit; the launcher cancels the call at the same deadline. Retries are
off and the time limit is high on purpose. The run directory and each step log are created exclusively, so a stamp
is never reused, even by a container Modal reschedules.
"""

import collections
import datetime
import importlib
import json
import math
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path

import budget_ledger
import modal
import hashlib
from decimal import Decimal

import paid_preflight
import sft_quote
from make_sft_plan import (HALF, V2, V2_FALLBACK_LIMIT_USD, V2_FALLBACK_SOURCE, V2_LIMIT_USD, V2_SOURCE,
                           V3FULL_LIMIT_USD, V3FULL_MEMORY_GUARD, V3FULL_RERUN_SOURCE, V3FULL_SOURCE, V3GPTOSS_LIMIT_USD,
                           V3GPTOSS_SOURCE, gate_command,
                           source_digests)
from make_sft_plan import GPUS as PLAN_GPUS, GPTOSS_TEACHER, OUTPUT, V3FULL, V3GPTOSS, VERILOG, config_value  # noqa: E402
from make_sft_plan import (V3_CHECKPOINTS, V2_DELIVER, V5, V5_LIMIT_USD, V5_PLAN_SHA256, V5_SOURCE,  # noqa: E402
                           plan_sha256, row_passes_problem, sha256_of, v5_recipe_problem)
from make_sft_plan import V6, V6_LIMIT_USD, V6_PLAN_SHA256, V6_SOURCE, v6_recipe_problem  # noqa: E402
from paid_preflight import verify_isolation, verify_new_destination

G_SRC = Path(os.environ.get("G_SRC", "/halo"))  # set locally: a clean export of the Halo checkout at the reviewed commit
HERE = Path(__file__).parent
HALO = Path("/halo")  # the export inside the container
CHECKOUT = HALO / "competition" / "verilog"
RUNS = Path("/vol/runs")
GPUS = int(os.environ.get("G_GPUS", "0"))  # required on the launcher's side; the image carries it into the container
CPUS, MEMORY_GIB = 4.0 * GPUS, 64 * GPUS
# Modal's published prices (modal.com/pricing, 5 Dec): H200 $0.001386/s per GPU, CPU $0.0000131/core/s, memory
# $0.00000222/GiB/s.
DOLLARS_PER_SECOND = GPUS * 0.001386 + CPUS * 0.0000131 + MEMORY_GIB * 0.00000222
APPROVED_CAP_USD = 15.0  # the owner's approved cap for the LoRA SFT run (5 Dec)
# Owner, 5 Dec ~13:00 UTC: SFT v2 (config f9423555) only may run up to $25 in all: a v2 plan whose approved_cap
# (make_sft_plan.v2_approval) names this source, its own training command, the export's rows by sha256 and their
# quote, launched at exactly that quote, and the ledger spends the approval once (budget_ledger.reserve_approved).
# Not a general raise: every other plan stays within APPROVED_CAP_USD.
SFT_V2_APPROVED_CAP_USD = Decimal(V2_LIMIT_USD)
# Owner, 5 Dec ~13:45 UTC: one packing-off rerun, up to $20, after the packed v2 run's memory-guard stop
# (make_sft_plan.V2_FALLBACK_SOURCE; verify_fallback_allowed), spent once. Not a general raise either.
# Owner, 5 Dec ~17:15 UTC: the scaled v3 job (v3full) once, up to $23.79 (make_sft_plan.V3FULL_SOURCE).
# Owner, 5 Dec ~17:45 UTC: one v3full rerun with the guard at 95%, up to $23.79, after attempt 1 is held.
APPROVALS = {V2_SOURCE: Decimal(V2_LIMIT_USD), V2_FALLBACK_SOURCE: Decimal(V2_FALLBACK_LIMIT_USD),
             V3FULL_SOURCE: Decimal(V3FULL_LIMIT_USD), V3FULL_RERUN_SOURCE: Decimal(V3FULL_LIMIT_USD),
             V3GPTOSS_SOURCE: Decimal(V3GPTOSS_LIMIT_USD)}
APPROVAL_VARIANT = {V2_SOURCE: "v2", V2_FALLBACK_SOURCE: "v2", V3FULL_SOURCE: "v3full",
                    V3FULL_RERUN_SOURCE: "v3full", V3GPTOSS_SOURCE: "v3gptoss"}  # the plan each one is for
if V5_LIMIT_USD is not None:  # the big run's one-off, once the owner gives its amount
    APPROVALS[V5_SOURCE] = Decimal(V5_LIMIT_USD)
    APPROVAL_VARIANT[V5_SOURCE] = "v5"
if V6_LIMIT_USD is not None:  # the v6 one-off (owner, 8 Dec), once its amount is approved
    APPROVALS[V6_SOURCE] = Decimal(V6_LIMIT_USD)
    APPROVAL_VARIANT[V6_SOURCE] = "v6"
MEASURED_RULE = {V5_SOURCE: "v5", V6_SOURCE: "v6"}  # the approvals capped at 2x the measured rate, and their plan
SINGLE_USE = {V2_FALLBACK_SOURCE, V3FULL_SOURCE, V3FULL_RERUN_SOURCE, V3GPTOSS_SOURCE, V5_SOURCE, V6_SOURCE}  # spent by one job, whatever it costs
MEMORY_POLL_S = 10
MEMORY_MAX_BLIND = 3  # readings in a row without every GPU's memory (nvidia-smi failed, timed out, malformed, short)
LIMIT_HOURS = 8
# Steps are stopped this long (at most a tenth of the time left at the start) before the dollar deadline, so the
# checkpoint inventory and the volume commit after them finish inside it (the commit of a stopped run's saves too).
COMMIT_MARGIN_S = 300
# A GPU container's startup is billed outside its execution timeout: bounded here, and taken off the execution time,
# with TEARDOWN_S for the container's exit, so one attempt cannot run past the dollar deadline without the launcher.
STARTUP_LIMIT_S = 300
TEARDOWN_S = 60
RENDER_GATE = ("render-gate", "check_render_tokens.py")
TAIL_BYTES = 3000

# Every local module this file imports, directly or through another: the container imports this file too, so each
# must be in the image (test_launchers imports this file beside these modules only).
SHIPPED = ("budget_ledger", "paid_preflight", "make_sft_plan", "sft_quote")
STARTUP_CHECK_S = 900  # the image's pull and imports must answer within this, before any GPU starts

# Modal builds layers in order and refuses an image step after a local mount, so .env comes before them.
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .env({"G_GPUS": str(GPUS)})
    .add_local_dir(G_SRC, "/halo", ignore=["**/__pycache__/**", "**/.DS_Store", ".git/**"])
    .add_local_python_source(*SHIPPED)
)
app = modal.App("halo-chip-g", image=image)


@app.function(cpu=1.0, memory=1024, timeout=STARTUP_CHECK_S, retries=0)
def ping() -> str:
    """Answers once a container of the job's image has started and imported this file (every SHIPPED module): the
    launcher waits for it before spawning the GPU job, so an image that cannot start never rents a GPU."""
    return "ok"
volume = modal.Volume.from_name("halo-chip-g", create_if_missing=True)


def verify_plan(plan) -> tuple[list, list]:
    """(steps, deliver) of a plan; SystemExit unless it is the documented object, is for this job's G_GPUS, starts with
    the render gate, has distinct file-name labels, and delivers relative paths under the run directory."""
    if not isinstance(plan, dict) or not {"steps", "deliver", "gpus"} <= set(plan) <= \
            {"steps", "deliver", "gpus", "approved_cap", "quoted_cap", "memory_guard", "epochs", "checkpoints",
             "download", "sources_sha256"}:
        raise SystemExit('the plan must be {"steps": [[label, command], ...], "deliver": [path, ...], "gpus": n} '
                         '(optionally "approved_cap" and "memory_guard")')
    if plan["gpus"] != GPUS:
        raise SystemExit(f"the plan is for {plan['gpus']} GPUs; set G_GPUS={plan['gpus']} (now {GPUS})")
    steps, deliver = plan["steps"], plan["deliver"]
    if not steps or not all(isinstance(s, list) and len(s) == 2 and all(isinstance(x, str) for x in s) for s in steps):
        raise SystemExit("the plan needs at least one [label, command] step")
    label, command = steps[0]
    if label != RENDER_GATE[0] or RENDER_GATE[1] not in command:
        raise SystemExit(f"the first step must be the render gate ({RENDER_GATE[0]!r} running {RENDER_GATE[1]})")
    labels = [label for label, _ in steps]
    if len(set(labels)) != len(labels) or any(not l or "/" in l or l.startswith(".") for l in labels):
        raise SystemExit(f"step labels must be distinct file names: {labels}")
    if plan.get("download", "all") not in ("final", "all"):
        raise SystemExit(f"download must be 'final' (the last delivered path) or 'all'; got {plan['download']!r}")
    for key in ("epochs", "checkpoints"):
        if key in plan and not (type(plan[key]) is int and plan[key] >= 1):
            raise SystemExit(f"{key} must be a positive int; got {plan[key]!r}")
    if plan.get("approved_cap") and plan.get("quoted_cap"):
        raise SystemExit("a plan carries an owner approval or a quoted cap, not both")
    guard = plan.get("memory_guard")
    if guard is not None and not (isinstance(guard, dict) and set(guard) == {"step", "fraction"}
                                  and guard["step"] in labels and isinstance(guard["fraction"], float)
                                  and 0 < guard["fraction"] < 1):
        raise SystemExit(f"memory_guard must be {{'step': a step label, 'fraction': between 0 and 1}}; got {guard!r}")
    if not deliver or any(not isinstance(p, str) or p.startswith("/") or ".." in Path(p).parts or "**" in p
                          for p in deliver):
        raise SystemExit("deliver must list at least one relative path under the run directory (a '*' may stand "
                         "for part of one path component)")
    return steps, deliver


def checkpoint_order(path: str) -> list:
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path)]


def resolve_deliver(run: Path, deliver: list[str]) -> list[str]:
    """The paths under ``run`` that ``deliver`` names, a pattern with '*' expanded to what exists (numbers in
    numeric order, so checkpoint-25 before checkpoint-100)."""
    paths = []
    for pattern in deliver:
        if "*" in pattern:
            paths += sorted((str(p.relative_to(run)) for p in run.glob(pattern)), key=checkpoint_order)
        else:
            paths.append(pattern)
    return paths


def half_variant(steps) -> str | None:
    """The HALF variant whose config the plan's gate names (exactly one), else None."""
    named = [k for k, f in HALF.items() if len(steps) >= 2 and f" --sft-config {f['config']} " in steps[0][1] + " "]
    return named[0] if len(named) == 1 else None


def verify_sources(plan: dict, export: Path) -> None:
    """For a plan with sources_sha256: it names exactly the gate's --completions files, and each still hashes to its
    recorded digest in ``export`` (a gitignored source travels with G_SRC unchecked by git); SystemExit otherwise."""
    if "sources_sha256" not in plan:
        return
    gate = plan["steps"][0][1].split()
    named = [gate[i + 1] for i, word in enumerate(gate[:-1]) if word == "--completions"]
    recorded = plan["sources_sha256"]
    if not isinstance(recorded, dict) or sorted(recorded) != sorted(named):
        raise SystemExit(f"sources_sha256 must name exactly the gate's sources {named}")
    if source_digests(export, named) != recorded:
        raise SystemExit("a gate source in G_SRC does not hash to the plan's sources_sha256")


def simulator_reward(export: Path, task_dir: str, answer: str) -> float | None:
    """The scorer's reward for ``answer`` on ``task_dir``, scored by the export's own score.py in a fresh process run
    from its Verilog folder (nothing of one export's scorer is cached for another)."""
    code = "import json, sys, score; print(json.dumps(score.score(sys.argv[1], sys.stdin.read()).get('reward')))"
    done = subprocess.run([sys.executable, "-c", code, task_dir], input=answer, capture_output=True, text=True,
                          cwd=(export / VERILOG).resolve(), timeout=600)
    if done.returncode != 0:
        raise SystemExit(f"the scorer failed on {task_dir}: {done.stderr[-400:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


def verify_v3gptoss(plan: dict, export: Path, hard_list: Path, reward=simulator_reward) -> None:
    """The v3gptoss small test as the owner approved it, before anything is reserved: its one-off approval, exactly
    the two steps make_sft_plan writes (gate, then the packed 1-epoch training of its own config on 2 GPUs, guard
    0.95), and rows that are v3full's 1,491 base rows unchanged plus gpt-oss-120b rows from the hard questions only,
    at most 25% of all rows. SystemExit otherwise."""
    approval = plan.get("approved_cap") or {}
    if approval.get("source") != V3GPTOSS_SOURCE or plan.get("quoted_cap"):
        raise SystemExit("a v3gptoss plan runs only under its own one-off approval (approved_cap)")
    train = f"torchrun --nproc_per_node={PLAN_GPUS} scripts/training/sft.py {V3GPTOSS['config']} {OUTPUT}"
    if plan["steps"] != [["render-gate", gate_command(export, half="v3gptoss")], ["sft-ep2-lora", train]]:
        raise SystemExit("a v3gptoss plan must be exactly make_sft_plan's two steps (its gate, its packed training)")
    if plan.get("gpus") != PLAN_GPUS or GPUS != PLAN_GPUS or plan.get("memory_guard") != V3FULL_MEMORY_GUARD \
            or approval.get("epochs") != 1 or approval.get("train") != train:
        raise SystemExit(f"a v3gptoss plan runs on {PLAN_GPUS} GPUs, 1 epoch, guard {V3FULL_MEMORY_GUARD}")
    config = (export / V3GPTOSS["config"]).read_text()
    if config_value(config, "packing") != "true" or config_value(config, "num_train_epochs") != "1":
        raise SystemExit(f"{V3GPTOSS['config']} must pack and train 1 epoch, as v3full")
    rows = (export / V3GPTOSS["rows"]).read_text().splitlines()
    marks = json.loads((export / V3GPTOSS["manifest"]).read_text())["rows"]
    if len(marks) != len(rows) or [m["row"] for m in marks] != list(range(len(rows))):
        raise SystemExit("the v3gptoss manifest does not list every row once, in order")
    base = [line for line, m in zip(rows, marks) if m["origin"] == "base"]
    teacher = [m for m in marks if m["origin"] != "base"]
    want = (export / V3FULL["rows"]).read_text().splitlines()
    if collections.Counter(base) != collections.Counter(want):
        raise SystemExit("the v3gptoss base rows are not v3full's rows, unchanged")
    hard = set(json.loads(hard_list.read_text())["tasks"])
    if any(m["origin"] != "teacher" or m.get("source") != "model:openai/gpt-oss-120b" or m["task"] not in hard
           for m in teacher):
        raise SystemExit("every added row must be a gpt-oss-120b teacher row on a hard question")
    if not teacher or 4 * len(teacher) > len(rows):
        raise SystemExit(f"teacher rows {len(teacher)} of {len(rows)}: none, or more than 25%")
    pinned = (plan.get("sources_sha256") or {}).get(GPTOSS_TEACHER)
    teacher_bytes = (export / GPTOSS_TEACHER).read_bytes()
    if pinned is None or hashlib.sha256(teacher_bytes).hexdigest() != pinned:
        raise SystemExit(f"{GPTOSS_TEACHER} must be a pinned gate source (sources_sha256) and hash to its pin")
    records = {}  # each added row checked against its own pinned record and the simulator, not the manifest's labels
    for line in teacher_bytes.decode().splitlines():
        rec = json.loads(line)
        records[rec["completion_id"]] = rec
    for line, mark in zip(rows, marks):
        if mark["origin"] == "base":
            continue
        rec = records.get(mark.get("completion_id"))
        if rec is None or rec.get("source") != "model:openai/gpt-oss-120b" or rec.get("task") != mark["task"] \
                or rec.get("finish_reason") != "stop":
            raise SystemExit(f"row {mark['row']}: no finished gpt-oss-120b record of task {mark['task']} behind it")
        answer = json.loads(line)["prompt"][-1]["content"].rpartition("</think>")[2]
        if reward(export, rec["task_dir"], answer) != 1.0:
            raise SystemExit(f"row {mark['row']}: its design does not pass the simulator on {rec['task_dir']}")


def verify_training_step(steps, half: str | None) -> None:
    """SystemExit unless the plan is the gate and exactly make_sft_plan's one training command for the config that
    gate names (a v2 or half-epoch gate; packed or packing-off). The generic (v1) plan is retired, so no other step
    text, however spelled, reaches the shell."""
    v2_gate = "--sft-config" in steps[0][1] and not half
    config = HALF[half]["config"] if half else V2["config"] if v2_gate else None
    if config is None:
        raise SystemExit("only a v2 or half-epoch plan launches: its gate names the config its one training step runs")
    train_cmd = f"torchrun --nproc_per_node={PLAN_GPUS} scripts/training/sft.py {config}"
    if len(steps) != 2 or steps[1][1] not in (f"{train_cmd} {OUTPUT}", f"{train_cmd} --packing=false {OUTPUT}"):
        raise SystemExit(f"the training step must be exactly make_sft_plan's for {config}, its gate's config")


def verify_v5(plan: dict, export: Path) -> None:
    """The big run as the owner approved it, before anything is reserved: its own one-off (cap at 2x the measured
    rate), exactly make_sft_plan's two steps (its gate, its packed 1-epoch training on 2 GPUs, guard 0.95), saves at
    the half and end of the epoch (both kept), and pinned gate sources. Row provenance (Lightning's exact turns, repairs, the gpt-oss
    fallback, each part against its own task set) is the render gate's, the plan's first step. SystemExit otherwise."""
    approval = plan.get("approved_cap") or {}
    if approval.get("source") != V5_SOURCE or plan.get("quoted_cap") or approval.get("cap_rule") != "measured":
        raise SystemExit("a v5 plan runs only under its own one-off approval at the measured-rate cap")
    if V5_PLAN_SHA256 is None or plan_sha256(plan) != V5_PLAN_SHA256:
        raise SystemExit("a v5 plan runs only as the very plan the owner approved (make_sft_plan.V5_PLAN_SHA256)")
    train = f"torchrun --nproc_per_node={PLAN_GPUS} scripts/training/sft.py {V5['config']} {OUTPUT}"
    if plan["steps"] != [["render-gate", gate_command(export, half="v5")], ["sft-ep2-lora", train]]:
        raise SystemExit("a v5 plan must be exactly make_sft_plan's two steps (its gate, its packed training)")
    if plan.get("gpus") != PLAN_GPUS or GPUS != PLAN_GPUS or plan.get("memory_guard") != V3FULL_MEMORY_GUARD \
            or approval.get("epochs") != 1 or approval.get("train") != train \
            or plan.get("checkpoints") != V3_CHECKPOINTS:
        raise SystemExit(f"a v5 plan runs on {PLAN_GPUS} GPUs, 1 epoch, {V3_CHECKPOINTS} saves, guard "
                         f"{V3FULL_MEMORY_GUARD}")
    problem = v5_recipe_problem((export / V5["config"]).read_text())
    if problem:
        raise SystemExit(f"{V5['config']}: {problem}")
    if plan.get("deliver") != [V2_DELIVER] or plan.get("download") != "final":
        raise SystemExit(f"a v5 plan delivers {V2_DELIVER} and downloads the final adapter only")
    pins = {"config_sha256": V5["config"], "manifest_sha256": V5["manifest"], "row_passes_sha256": V5["row_passes"],
            "unsolved_sha256": V5["unsolved"]}
    for key, path in pins.items():
        if approval.get(key) != sha256_of(export / path):
            raise SystemExit(f"{path} is not the file the v5 approval was made on ({key})")
    problem = row_passes_problem(export, V5)
    if problem:
        raise SystemExit(problem)
    if not plan.get("sources_sha256"):
        raise SystemExit("a v5 plan pins its gate sources (sources_sha256)")


def verify_v6(plan: dict, export: Path) -> None:
    """v6 as the owner approved it, before anything is reserved: its own one-off at the measured-rate cap, the very
    plan approved (V6_PLAN_SHA256), make_sft_plan's two steps (its gate, its packed 1-epoch training on 2 GPUs, guard
    0.95), half and end saves, pinned gate sources, and a config that is v3full's with only the learning rate changed
    (v6_recipe_problem), on v3full's rows and manifest. SystemExit otherwise."""
    approval = plan.get("approved_cap") or {}
    if approval.get("source") != V6_SOURCE or plan.get("quoted_cap") or approval.get("cap_rule") != "measured":
        raise SystemExit("a v6 plan runs only under its own one-off approval at the measured-rate cap")
    if V6_PLAN_SHA256 is None or plan_sha256(plan) != V6_PLAN_SHA256:
        raise SystemExit("a v6 plan runs only as the very plan the owner approved (make_sft_plan.V6_PLAN_SHA256)")
    train = f"torchrun --nproc_per_node={PLAN_GPUS} scripts/training/sft.py {V6['config']} {OUTPUT}"
    if plan["steps"] != [["render-gate", gate_command(export, half="v6")], ["sft-ep2-lora", train]]:
        raise SystemExit("a v6 plan must be exactly make_sft_plan's two steps (its gate, its packed training)")
    if plan.get("gpus") != PLAN_GPUS or GPUS != PLAN_GPUS or plan.get("memory_guard") != V3FULL_MEMORY_GUARD \
            or approval.get("epochs") != 1 or approval.get("train") != train \
            or plan.get("checkpoints") != V3_CHECKPOINTS:
        raise SystemExit(f"a v6 plan runs on {PLAN_GPUS} GPUs, 1 epoch, {V3_CHECKPOINTS} saves, guard "
                         f"{V3FULL_MEMORY_GUARD}")
    problem = v6_recipe_problem((export / V6["config"]).read_text(), (export / V3FULL["config"]).read_text())
    if problem:
        raise SystemExit(f"{V6['config']}: {problem}")
    if plan.get("deliver") != [V2_DELIVER] or plan.get("download") != "final":
        raise SystemExit(f"a v6 plan delivers {V2_DELIVER} and downloads the final adapter only")
    pins = {"config_sha256": V6["config"], "v3full_config_sha256": V3FULL["config"],
            "manifest_sha256": V6["manifest"], "rows_sha256": V6["rows"]}
    for key, path in pins.items():
        if approval.get(key) != sha256_of(export / path):
            raise SystemExit(f"{path} is not the file the v6 approval was made on ({key})")
    if not plan.get("sources_sha256"):
        raise SystemExit("a v6 plan pins its gate sources (sources_sha256)")


def verify_budget(budget: float, plan: dict | None = None, export: Path | None = None) -> Decimal:
    """The cap as dollars; SystemExit unless G_GPUS was given and ``budget`` is finite, positive and within
    APPROVED_CAP_USD, or, for a plan with an approved_cap, exactly its bound quote (see SFT_V2_APPROVED_CAP_USD)."""
    if "G_GPUS" not in os.environ or not 1 <= GPUS <= 8:
        raise SystemExit("set G_GPUS to the number of H200s (1 to 8)")
    approval = (plan or {}).get("approved_cap") or (plan or {}).get("quoted_cap")
    if not approval:
        if not math.isfinite(budget) or not 0 < budget <= APPROVED_CAP_USD:
            raise SystemExit(f"the cap must be a positive number of dollars, at most the approved ${APPROVED_CAP_USD}")
        return Decimal(str(budget))
    steps = plan["steps"]
    if plan.get("quoted_cap"):  # a half-epoch variant (v3, v4, v3full): its rows' quote, within the general limit
        limit = Decimal(str(APPROVED_CAP_USD))
        files = HALF.get(half_variant(steps) or "")
        if files is None:
            raise SystemExit("quoted_cap is for a half-epoch plan (v3, v4, v3full), whose gate names its config")
        if half_variant(steps) in ("v5", "v6") or {"source", "cap_rule"} & set(approval):
            raise SystemExit("a quoted_cap is never the v5 or v6 approval and never uses the measured-rate rule")
    else:
        source = approval.get("source")
        limit, variant = APPROVALS.get(source), APPROVAL_VARIANT.get(source)
        files = V2 if variant == "v2" else HALF.get(variant or "")
        named = len(steps) >= 2 and (half_variant(steps) == variant if variant != "v2" else
                                     f"--sft-config {V2['config']} " in steps[0][1] + " " and not half_variant(steps))
        if limit is None or files is None or approval.get("limit_usd") != str(limit) or not named:
            raise SystemExit("approved_cap is one of the owner's approvals (SFT v2, v3full) and only the plan it "
                             "names may carry it")
    if approval.get("train") != steps[1][1]:
        raise SystemExit("the approval names another training command than the plan runs")
    if approval.get("source") in (V3FULL_RERUN_SOURCE, V3GPTOSS_SOURCE) and \
            plan.get("memory_guard") != V3FULL_MEMORY_GUARD:
        raise SystemExit(f"the v3full rerun approval is for the plan with the guard at {V3FULL_MEMORY_GUARD}")
    if approval.get("source") in (V3FULL_RERUN_SOURCE, V3GPTOSS_SOURCE) and "--packing=false" in steps[1][1]:
        raise SystemExit("the v3full rerun approval is for the same (packed) plan only, as the owner approved it")
    if approval.get("source") == V3GPTOSS_SOURCE and not plan.get("sources_sha256"):
        raise SystemExit("the v3gptoss approval is for a plan that pins its gate sources (sources_sha256)")
    if approval.get("source") == V2_FALLBACK_SOURCE and "--packing=false" not in steps[1][1]:
        raise SystemExit("the fallback approval is for the packing-off rerun only")
    rows = (export or G_SRC) / files["rows"]
    if not rows.is_file() or hashlib.sha256(rows.read_bytes()).hexdigest() != approval.get("rows_sha256"):
        raise SystemExit(f"the approval was quoted on other rows than {rows}; rebuild the plan from this export")
    epochs = approval.get("epochs", plan.get("epochs", 0))
    if type(epochs) is not int or epochs < 1:
        raise SystemExit(f"the approval's epochs must be a positive int; got {epochs!r}")
    variant = MEASURED_RULE.get(approval.get("source"))
    measured = bool(plan.get("approved_cap")) and variant is not None \
        and APPROVAL_VARIANT.get(approval.get("source")) == variant and half_variant(steps) == variant \
        and approval.get("cap_rule") == "measured"
    if approval.get("cap_rule") is not None and not measured:
        raise SystemExit("only the v5 or v6 approval on its own plan uses the measured-rate cap")
    quote = sft_quote.measured_cap(sft_quote.row_chars(rows), epochs) if measured \
        else sft_quote.estimate(sft_quote.row_chars(rows), epochs, sft_quote.LONG_ROW_MARGIN)[1]
    if not quote.is_finite() or quote <= 0:
        raise SystemExit(f"the quote ${quote} is not a positive number of dollars")
    if str(quote) != approval.get("cap_usd") or Decimal(str(budget)) != quote or quote > limit:
        raise SystemExit(f"the launch cap must be the plan's quote ${quote} (recorded ${approval.get('cap_usd')}), "
                         f"at most the approved ${limit}; got ${budget}")
    return quote


def verify_rerun_allowed(ledger_path: Path) -> None:
    """SystemExit unless the first v3full attempt (approval V3FULL_SOURCE) is in the ledger, held or settled."""
    first = [r for r in json.loads(ledger_path.read_text())["reservations"] if r.get("approval") == V3FULL_SOURCE]
    if not first or any(r.get("charged_usd") is None or r.get("released") or r.get("charged_basis") == "released"
                        for r in first):
        raise SystemExit("refused before anything was rented: the v3full rerun follows attempt 1, which must be in "
                         "the ledger and held or settled first")


def verify_fallback_allowed(ledger_path: Path, here: Path) -> None:
    """SystemExit unless a packed v2 run (approval V2_SOURCE) is held or settled in the ledger and its report
    (G-results/<run>/report.json, downloaded by this launcher) shows a step stopped by the memory guard."""
    packed = [r for r in json.loads(ledger_path.read_text())["reservations"] if r.get("approval") == V2_SOURCE]
    if not packed:
        raise SystemExit("refused before anything was rented: no packed v2 run is in the ledger; the packing-off "
                         "fallback follows its memory-guard stop")
    if any(r.get("charged_usd") is None for r in packed):
        raise SystemExit("refused before anything was rented: the packed v2 run must be held or settled first")
    for r in packed:
        report = here / "G-results" / r["run"] / "report.json"
        steps = json.loads(report.read_text()) if report.is_file() else []
        if any(str(step.get("exit", "")).startswith("memory guard") for step in steps):
            return
    raise SystemExit("refused before anything was rented: no packed v2 run was stopped by the memory guard "
                     f"(reports of {[r['run'] for r in packed]}); the fallback is for that case only")


def delivery_record(run: Path, paths: list[str]) -> list[dict]:
    """Each delivered path under ``run`` with its size in bytes (every file under it), for delivered.json."""
    def size(path: Path) -> int:
        return path.stat().st_size if path.is_file() else sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return [{"path": p, "bytes": size(run / p)} for p in paths]


def chosen_downloads(record: list[dict], plan: dict) -> list[str]:
    """The delivered paths the launcher downloads: the last one (in checkpoint order) for "download": "final", every
    one for "all" or no field; the rest stay on the volume (owner, 5 Dec: the Mac's disk is nearly full)."""
    paths = [entry["path"] for entry in record]
    return paths[-1:] if plan.get("download") == "final" else paths


def verify_deliveries(paths: list[str], plan: dict) -> None:
    """SystemExit unless a plan with "epochs" delivered exactly that many paths for its pattern (one per epoch)."""
    expected = plan.get("checkpoints", plan.get("epochs"))
    if expected is not None and len(paths) != expected * len(plan["deliver"]):
        raise SystemExit(f"the run delivered {len(paths)} paths, not {expected} epoch checkpoints: {paths}")


def descendants(root: int, known: set) -> set:
    """(pid, start time) of ``root`` and every process descended from it or from a ``known`` one still alive with the
    same start time (by parent pid, so a worker in its own session or a re-parented orphan is found)."""
    run = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,lstart="], capture_output=True, text=True, timeout=30)
    children, start = {}, {}
    for line in run.stdout.splitlines():
        parts = line.split()
        if len(parts) == 7:
            pid, ppid = int(parts[0]), int(parts[1])
            children.setdefault(ppid, []).append(pid)
            start[pid] = " ".join(parts[2:])
    found, todo = set(), [root] + [pid for pid, began in known if start.get(pid) == began]
    while todo:
        pid = todo.pop()
        if pid in start and (pid, start[pid]) not in found:
            found.add((pid, start[pid]))
            todo += children.get(pid, [])
    return found


def kill_tree(root: int, known: set) -> None:
    """SIGKILL ``root``, its process group and every descendant (``descendants``), until none is left (10 s at most)."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            members = descendants(root, known)
        except (OSError, ValueError, subprocess.SubprocessError):
            members = {(root, "")}
        alive = False
        for pid, _ in members:
            try:
                os.kill(pid, signal.SIGKILL)
                alive = True
            except (ProcessLookupError, PermissionError):
                pass
        try:
            os.killpg(root, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        if not alive:
            return
        time.sleep(0.1)


def gpu_memory() -> list[tuple[int, int]] | None:
    """(used, total) MiB of each GPU row nvidia-smi reports that parses, each row on its own (an "N/A" row is left
    out, so the reading is short and counts as blind, while the rows that parse are still checked); None when
    nvidia-smi cannot be run (failure, timeout)."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    rows = []
    for line in out.splitlines():
        try:
            used, total = (int(x) for x in line.split(","))
        except ValueError:
            continue
        rows.append((used, total))
    return rows


def watch_memory(query, fraction: float, kill, finished, interval: float = MEMORY_POLL_S, gpus: int = GPUS,
                 max_blind: int = MEMORY_MAX_BLIND, track=lambda: None) -> dict:
    """Poll ``query()`` ((used, total) per GPU) and ``track()`` until ``finished()``. Any GPU read past ``fraction`` of
    its total, in a complete or a partial reading, or ``max_blind`` readings in a row without all ``gpus`` (None,
    short or malformed; only a complete reading resets the count), calls ``kill()`` and ends the watch. Returns {"used_mib", "total_mib", "stop": "over", "blind" or None}."""
    peak, blind = {"used_mib": 0, "total_mib": 0, "stop": None}, 0
    while not finished():
        track()
        reading = query()
        reading = reading if isinstance(reading, list) else []
        for used, total in reading:  # every GPU read, a partial reading too: an overrun stops at once
            if used > peak["used_mib"]:
                peak.update(used_mib=used, total_mib=total)
            if used > fraction * total:
                peak["stop"] = "over"
        blind = 0 if len(reading) == gpus else blind + 1  # only a complete reading resets the blind count
        if blind >= max_blind:
            peak["stop"] = "blind"
        if peak["stop"]:
            kill()
            break
        time.sleep(interval)
    return peak


ADAPTER_WEIGHT_NAMES = ("adapter_model.safetensors", "adapter_model.bin")  # halo/checkpoint/format.py
ADAPTER_CONFIG_FILE = "adapter_config.json"


def _adapter_complete(checkpoint: Path) -> bool:
    """A loadable adapter: its config and one of Halo's weight files, each a nonempty regular file."""
    adapter = checkpoint / "resume_adapter"

    def nonempty(path: Path) -> bool:
        return path.is_file() and not path.is_symlink() and path.stat().st_size > 0

    return nonempty(adapter / ADAPTER_CONFIG_FILE) and any(nonempty(adapter / n) for n in ADAPTER_WEIGHT_NAMES)


def write_inventory(run: Path) -> None:
    """runs/<stamp>/checkpoints.json: every checkpoint the run has left so far, complete when the trainer published
    its trainer_state.json (written last) and the adapter is there. Background commits carry it to the volume."""
    inventory = [{"checkpoint": p.name, "complete": (p / "trainer_state.json").is_file() and _adapter_complete(p)}
                 for p in sorted(run.glob("sft/checkpoint-*"), key=lambda p: checkpoint_order(p.name))]
    tmp = run / "checkpoints.json.tmp"
    tmp.write_text(json.dumps(inventory, indent=1))
    tmp.replace(run / "checkpoints.json")


def tail(path: Path) -> str:
    with open(path, "rb") as f:
        f.seek(max(0, f.seek(0, 2) - TAIL_BYTES))
        return f.read().decode(errors="replace")


# cpu and memory as (request, limit), both the priced values: usage cannot exceed what the deadline was priced on.
@app.function(gpu=f"H200:{GPUS}", cpu=(CPUS, CPUS), memory=(MEMORY_GIB * 1024, MEMORY_GIB * 1024),
              timeout=LIMIT_HOURS * 3600, startup_timeout=STARTUP_LIMIT_S, retries=0,
              volumes={"/vol": volume})
def train(plan: dict, stamp: str, deadline: float) -> list[dict]:
    """Every step of ``plan`` in order, inside the container, all before ``deadline`` (epoch seconds, one clock for
    the whole job, set by the launcher when it started): the isolation check, each step (its process group is killed
    at the deadline) and each volume commit. Stops at the first failed step. Refuses a run directory that exists."""
    steps, deliver = verify_plan(plan)
    if time.time() >= deadline:  # started after the allowance: nothing runs (no process is killed, so no crash retry)
        return [{"step": "start", "exit": "budget reached before the job started", "minutes": 0.0, "tail": ""}]
    verify_isolation(CHECKOUT, timeout=max(0.0, deadline - time.time()))
    RUNS.mkdir(parents=True, exist_ok=True)
    run = RUNS / stamp
    try:
        run.mkdir()
    except FileExistsError:
        raise SystemExit(f"{run} exists: a stamp's outputs are never reused") from None
    env = dict(os.environ, HF_HOME="/vol/hf", WANDB_MODE="disabled", PYTHONPATH="/halo")  # the checkout, not the image copy
    done = []
    stop_inventory = threading.Event()
    inventory_writer = threading.Thread(
        target=lambda: [write_inventory(run) for _ in iter(lambda: stop_inventory.wait(60), True)],
        daemon=True)  # current every minute, so a hard stop still leaves a recent one
    inventory_writer.start()
    work_deadline = deadline - min(COMMIT_MARGIN_S, max(0.0, deadline - time.time()) / 10)
    for label, command in steps:
        began = time.time()
        if began >= work_deadline:
            done.append({"step": label, "exit": "budget reached", "minutes": 0.0, "tail": ""})
            (run / "report.json").write_text(json.dumps(done, indent=2))
            break
        log_path = run / f"{label}.log"
        guard = plan.get("memory_guard") if plan.get("memory_guard", {}).get("step") == label else None
        peak = {}
        with open(log_path, "x") as log:
            proc = subprocess.Popen(["bash", "-o", "pipefail", "-c", command.format(run=run)], cwd=HALO, env=env,
                                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            watcher, known = None, set()
            if guard:  # stops the step past the fraction of a GPU's memory (owner: rerun with packing off)
                def track():
                    try:
                        known.update(descendants(proc.pid, known))
                    except (OSError, ValueError, subprocess.SubprocessError):
                        pass
                watcher = threading.Thread(target=lambda: peak.update(watch_memory(
                    gpu_memory, guard["fraction"], lambda: kill_tree(proc.pid, known),
                    lambda: proc.poll() is not None, track=track)), daemon=True)
                watcher.start()
            try:
                code = proc.wait(timeout=max(0.0, work_deadline - time.time()))
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                code = "budget reached"
            if watcher is not None:
                watcher.join(timeout=MEMORY_POLL_S * 3)
                if peak.get("stop") == "over":
                    code = f"memory guard: a GPU used {peak['used_mib']} of {peak['total_mib']} MiB"
                elif peak.get("stop") == "blind":
                    code = f"memory guard: {MEMORY_MAX_BLIND} GPU memory readings in a row failed"
        done.append({"step": label, "exit": code, "minutes": round((time.time() - began) / 60, 1),
                     "tail": tail(log_path), **({"gpu_peak_mib": peak.get("used_mib")} if guard else {})})
        (run / "report.json").write_text(json.dumps(done, indent=2))
        last_ok = code == 0 and label == steps[-1][0]
        if time.time() < work_deadline and not last_ok:  # the last step's saves go in the one final commit below
            volume.commit()
        print("STEP", json.dumps({k: v for k, v in done[-1].items() if k != "tail"}), flush=True)
        if code != 0 or time.time() >= work_deadline:
            break
    stop_inventory.set()
    inventory_writer.join()
    write_inventory(run)  # the final one; the launcher fetches it always
    if len(done) == len(steps) and all(step["exit"] == 0 for step in done):
        delivered = resolve_deliver(run, deliver)
        (run / "delivered.json").write_text(json.dumps(delivery_record(run, delivered)))  # what the launcher reads
        complete = {c["checkpoint"] for c in json.loads((run / "checkpoints.json").read_text()) if c["complete"]}
        try:
            verify_deliveries(delivered, plan)
            unfinished = [p for p in delivered if p.startswith("sft/checkpoint-") and p.split("/")[1] not in complete]
            if unfinished:  # a save with no trainer state or no adapter is no deliverable
                raise SystemExit(f"incomplete checkpoints delivered: {unfinished}")
        except SystemExit as short:
            done.append({"step": "deliver", "exit": str(short), "minutes": 0.0, "tail": ""})
    if time.time() >= deadline:  # nothing below would be published: say so instead of returning success
        done.append({"step": "finalize", "exit": "budget reached before the final commit", "minutes": 0.0, "tail": ""})
    (run / "report.json").write_text(json.dumps(done, indent=2))
    volume.commit()  # report, inventory and delivery record together
    if time.time() >= deadline and not any(step["step"] == "finalize" for step in done):
        done.append({"step": "finalize", "exit": "budget reached during the final commit", "minutes": 0.0, "tail": ""})
    return done


def download(remote: str, local_dir: Path) -> None:
    """One `modal volume get` of ``remote`` into the existing folder ``local_dir``, which keeps the remote tree under
    it; SystemExit on failure (the files stay on the volume). Always into a folder: `modal volume get ... -` would
    stream the file to stdout followed by a 41-byte "Finished downloading" line."""
    local_dir.mkdir(parents=True, exist_ok=True)
    got = subprocess.run([str(paid_preflight.MODAL_CLI), "volume", "get", "halo-chip-g", remote, str(local_dir)],
                         check=False)
    if got.returncode != 0:
        raise SystemExit(f"download of {remote} failed (exit {got.returncode}); it stays on the volume")


def main() -> None:
    launched = time.time()  # the one budget clock: local checks, image build and the remote job all count
    plan = json.loads(Path(sys.argv[1]).read_text())
    budget = float(sys.argv[2])  # read before anything starts, so a bad argument costs nothing
    steps, deliver = verify_plan(plan)
    cap = verify_budget(budget, plan, G_SRC)
    if not plan.get("approved_cap"):
        cap = Decimal(sys.argv[2])  # as given, so the ledger records the cap the caller wrote
    if "G_SRC" not in os.environ:
        raise SystemExit("set G_SRC to the reviewed export")
    half = half_variant(steps)
    if steps[0][1] != gate_command(G_SRC, v2="--sft-config" in steps[0][1] and not half, half=half):
        raise SystemExit("the first step is not the render gate make_sft_plan.py writes for this export's manifest")
    verify_isolation(G_SRC / "competition" / "verilog")  # before anything is created on Modal
    verify_training_step(steps, half)
    if half == "v3gptoss":
        verify_v3gptoss(plan, G_SRC, HERE / "hard-questions.json")
    if (plan.get("approved_cap") or {}).get("source") == V5_SOURCE and half != "v5":
        raise SystemExit("the v5 approval is for the v5 plan only")
    if half == "v5":
        verify_v5(plan, G_SRC)
    if (plan.get("approved_cap") or {}).get("source") == V6_SOURCE and half != "v6":
        raise SystemExit("the v6 approval is for the v6 plan only")
    if half == "v6":
        verify_v6(plan, G_SRC)
    verify_sources(plan, G_SRC)  # an untracked gate source must be the one the plan was built from
    stamp = f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    dest = HERE / "G-results" / stamp
    verify_new_destination(dest)
    deadline = launched + budget / DOLLARS_PER_SECOND
    ledger = budget_ledger.ledger_path()
    launched_utc = datetime.datetime.fromtimestamp(launched, datetime.UTC).isoformat()
    if plan.get("approved_cap"):  # the owner's one-off approval is spent once (settled before any retry)
        source = plan["approved_cap"]["source"]
        fallback = source == V2_FALLBACK_SOURCE
        if fallback:
            verify_fallback_allowed(ledger, HERE)
        if source == V3FULL_RERUN_SOURCE:
            verify_rerun_allowed(ledger)
        budget_ledger.reserve_approved(ledger, stamp, "sft", cap, source, APPROVALS[source],
                                       single=source in SINGLE_USE,
                                       gpus=GPUS, launched_utc=launched_utc)
    else:
        budget_ledger.reserve(ledger, stamp, "sft", cap, gpus=GPUS, launched_utc=launched_utc)
    budget_ledger.claim(ledger, stamp, "sft", cap, claimed_by=stamp)  # used: never released at $0 while it runs
    dest.mkdir(parents=True)
    try:
        with modal.enable_output(), app.run():
            budget_ledger.annotate(ledger, stamp, app_id=app.app_id)  # eval_budget.py reads this app's billing rows
            try:  # a container that cannot import this file never answers: stop here, before any GPU
                ping.spawn().get(timeout=max(1.0, min(STARTUP_CHECK_S, deadline - time.time())))
            except Exception as error:  # noqa: BLE001 - any failure to start ends the launch
                raise SystemExit(f"the job's image did not start within {STARTUP_CHECK_S} s ({error!r}); no GPU job "
                                 "was spawned") from None
            execution = int(deadline - time.time() - STARTUP_LIMIT_S - TEARDOWN_S)
            if execution <= COMMIT_MARGIN_S:  # the image startup took the allowance: no GPU job
                raise SystemExit(f"only {execution} s of execution would be left in the cap; no GPU job was spawned")
            # Modal ends the job at its own timeouts even if this launcher is gone: startup bounded by the decorator's
            # startup_timeout, execution by the time left after it.
            call = train.with_options(timeout=execution).spawn(plan, stamp, deadline)
            print(f"call {call.object_id} stamp {stamp}; cap ${budget:.2f} = "
                  f"{(deadline - launched) / 60:.0f} min from launch", flush=True)
            watchdog = threading.Timer(max(0.0, deadline - time.time()),
                                       lambda: (print("dollar cap reached", flush=True), call.cancel()))
            watchdog.daemon = True
            watchdog.start()
            try:
                done = call.get()
                terminated = "returned"
                (dest / "report.json").write_text(json.dumps(done, indent=2))  # the terminal report
                for step in done:
                    print(step["step"], "exit", step["exit"], step["minutes"], "min\n", step["tail"][-800:], flush=True)
            except BaseException:
                try:
                    call.cancel()  # its end is not known: the reservation stays whole (ledger_hold refuses the bound)
                except Exception as error:  # noqa: BLE001 - recovery below runs whatever cancel did
                    print(f"cancel after the lost call failed: {error!r}", flush=True)
                for name in ("report.json", "checkpoints.json"):  # what the run left, provisional, if it can be had
                    try:
                        download(f"runs/{stamp}/{name}", dest / "volume-provisional")
                    except (SystemExit, Exception) as missing:  # noqa: BLE001 - each download on its own
                        print(f"after the lost call: {missing}", flush=True)
                raise
            finally:
                watchdog.cancel()
    finally:
        # An upper bound on what the job was billed: every second from launch at the published prices, rounded up.
        ended = time.time()
        spent = math.ceil((ended - launched) * DOLLARS_PER_SECOND * 100) / 100
        (dest / "spend.json").write_text(json.dumps({
            "stamp": stamp, "billed_at_most_usd": spent, "cap_usd": budget,
            "termination": "returned" if "terminated" in locals() else "unconfirmed",
            "ended_utc": datetime.datetime.fromtimestamp(ended, datetime.UTC).isoformat()}) + "\n")
        print(f"billed at most ${spent:.2f} (seconds from launch at published prices)", flush=True)
    download(f"runs/{stamp}/checkpoints.json", dest)
    if len(done) != len(steps) or any(step["exit"] != 0 for step in done):
        raise SystemExit(f"run {stamp} did not finish every step; see {dest / 'report.json'}")
    if any("*" in path for path in deliver):  # a pattern: fetch what the run resolved and recorded on the volume
        download(f"runs/{stamp}/delivered.json", dest)
        record = [entry if isinstance(entry, dict) else {"path": entry, "bytes": None}
                  for entry in json.loads((dest / "delivered.json").read_text())]
        verify_deliveries([entry["path"] for entry in record], plan)
        deliver = chosen_downloads(record, plan)
        for entry in record:
            if entry["path"] not in deliver:
                print(f"{entry['path']} ({entry['bytes']} bytes) stays on the volume at runs/{stamp}/", flush=True)
        print("downloading:", ", ".join(deliver), flush=True)
    for path in deliver:
        download(f"runs/{stamp}/{path}", dest / Path(path).parent)
    print(dest)


if __name__ == "__main__":
    main()
