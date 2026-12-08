"""Run a plan's render gate (its first step) on a CPU container in the training image, before any GPU is rented.

    G_SRC=<export at the reviewed commit> ~/.modal-venv/bin/modal run modal_gate_cpu.py --plan <plan.json>

Same image and export as modal_G.py (halo:hopper-1.3.0, the export at /halo, .git left out), the halo-chip-g volume
mounted read-only for the Hugging Face cache (HF_HOME=/vol/hf, offline: nothing is downloaded or written there).
First the GPU job's own in-container check (python3 -m eval.paid_requests in competition/verilog), then the plan's
gate command byte for byte, formatted as modal_G formats it, from /halo. 2 CPUs and 8 GiB, requests equal to limits
so the bill cannot burst past them, no GPU; the function's timeout and a local wall-clock watchdog stop it past MAX_S.
Writes the logs, exit codes and the export's git HEAD and status to gate-cpu-results/<stamp>/ and exits non-zero
unless both pass. Owner, 7 Dec: "run the v5 render gate inside the halo image on a cheap cpu container first
(~$0.20) so we dont burn $4-6 of gpu if it fails"."""

import datetime
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import modal

G_SRC = Path(os.environ.get("G_SRC", "/halo"))
MAX_S = 45 * 60  # about $0.10 at 2 CPUs + 8 GiB (modal.com/pricing, 7 Dec); the gate is expected at 10-30 min

image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .add_local_dir(G_SRC, "/halo", ignore=["**/__pycache__/**", "**/.DS_Store", ".git/**"])
)
app = modal.App("halo-chip-gate-cpu", image=image)
volume = modal.Volume.from_name("halo-chip-g").read_only()


@app.function(cpu=(2.0, 2.0), memory=(8192, 8192), timeout=MAX_S, retries=0, max_containers=1, scaledown_window=2,
              volumes={"/vol": volume})
def gate(command: str) -> dict:
    env = dict(os.environ, HF_HOME="/vol/hf", HF_HUB_OFFLINE="1", WANDB_MODE="disabled", PYTHONPATH="/halo")
    began = time.time()
    pre = subprocess.run(["python3", "-m", "eval.paid_requests"], cwd="/halo/competition/verilog", env=env,
                         capture_output=True, text=True)
    out = {"preflight_exit": pre.returncode, "preflight_log": pre.stdout + pre.stderr}
    if pre.returncode != 0:
        return {**out, "exit": None, "minutes": round((time.time() - began) / 60, 2), "log": ""}
    done = subprocess.run(["bash", "-o", "pipefail", "-c", command.format(run="/tmp/run")], cwd="/halo", env=env,
                          capture_output=True, text=True)
    return {**out, "exit": done.returncode, "minutes": round((time.time() - began) / 60, 2),
            "log": done.stdout + done.stderr}


def export_problems(plan: dict) -> list[str]:
    """Each file the plan pins, hashed in G_SRC: the gate's sources (sources_sha256) and every *_sha256 pin of its
    approval, at the path the plan's own gate command names (--sft-config, --sft-rows, --sft-manifest) or, for the
    rest, a known path. A pin with no known path is refused. A CPU pass speaks for the GPU gate only if the export
    holds these very bytes."""
    gate = plan["steps"][0][1].split()
    named = {flag: gate[i + 1] for i, flag in enumerate(gate[:-1]) if flag in ("--sft-config", "--sft-rows",
                                                                                "--sft-manifest")}
    paths = {"config_sha256": named.get("--sft-config"), "rows_sha256": named.get("--sft-rows"),
             "manifest_sha256": named.get("--sft-manifest"),
             "row_passes_sha256": "competition/verilog/data/train/sft_thinking_v5_row_passes.json",
             "unsolved_sha256": "competition/verilog/data/train/v5_unsolved_final.json",
             "v3full_config_sha256": "competition/verilog/configs/sft-lightning-verilog-lora-v3full.yaml"}
    cap = plan.get("approved_cap") or {}
    pins = dict(plan.get("sources_sha256") or {})
    problems = []
    for key, want in cap.items():
        if not key.endswith("_sha256"):
            continue
        if not paths.get(key):
            problems.append(f"{key}: no known file for this pin")
            continue
        pins[paths[key]] = want
    for path, want in sorted(pins.items()):
        file = G_SRC / path
        got = hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else None
        if got != want:
            problems.append(f"{path}: {got} != plan {want}")
    return problems if pins else ["the plan pins no file"]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=G_SRC, capture_output=True, text=True).stdout.strip()


@app.local_entrypoint()
def main(plan: str) -> None:
    steps = json.loads(Path(plan).read_text())["steps"]
    if steps[0][0] != "render-gate":
        raise SystemExit("the plan's first step is not its render gate")
    problems = export_problems(json.loads(Path(plan).read_text()))
    if problems:
        raise SystemExit("refused: G_SRC does not hold the plan's pinned files:\n" + "\n".join(problems))
    export = {"head": git("rev-parse", "HEAD"), "status": git("status", "--short", "--untracked-files=no")}
    if not export["head"]:
        raise SystemExit("refused: G_SRC is not a git checkout (no HEAD to record)")
    call, began = gate.spawn(steps[0][1]), time.time()
    result = None
    while result is None:
        try:
            result = call.get(timeout=10)
        except modal.exception.FunctionTimeoutError:
            raise SystemExit("gate failed: the container reached its timeout") from None
        except (TimeoutError, modal.exception.TimeoutError):  # still running
            if time.time() - began > MAX_S + 120:
                call.cancel(terminate_containers=True)
                raise SystemExit("gate cancelled: past the wall-clock limit") from None
        except Exception:
            call.cancel(terminate_containers=True)
            raise
    out = Path(__file__).parent / "gate-cpu-results" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    (out / "preflight.log").write_text(result["preflight_log"])
    (out / "gate.log").write_text(result["log"])
    (out / "result.json").write_text(json.dumps({
        "plan": plan, "export": export, "preflight_exit": result["preflight_exit"], "exit": result["exit"],
        "minutes": result["minutes"], "wall_s": round(time.time() - began)}, indent=1) + "\n")
    print("preflight exit", result["preflight_exit"], "| gate exit", result["exit"], "in", result["minutes"], "min;",
          out)
    print("\n".join((result["log"] or result["preflight_log"]).strip().splitlines()[-15:]))
    if result["preflight_exit"] != 0 or result["exit"] != 0:
        raise SystemExit(1)
