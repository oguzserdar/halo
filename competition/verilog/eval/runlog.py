"""The committed log of eval runs: every Verilog or general-check run appends one JSON line to eval/RUNS.jsonl.

The first line of the file is a header object; every later line is one run. HALO_RUNS_LOG points the log elsewhere
(the tests use a temporary file, so local checks never touch the committed log).
"""

import json
import os
import shlex
import sys
import time
from pathlib import Path

LOG = Path(__file__).resolve().parent / "RUNS.jsonl"
USES = ("debug", "val", "official", "gate")
HEADER = {
    "header": "One line per eval run (Verilog eval_pass1/run_eval and the general check run/score/gate), appended "
    "by eval/runlog.py. used_for is debug, val, official or gate. No decision (method, hyperparameters, checkpoint, "
    "prompt or decoding) is made from official numbers: they are reported after the recipe is frozen."
}


def log_path() -> Path:
    return Path(os.environ.get("HALO_RUNS_LOG") or LOG)


def append(*, used_for: str, model, model_revision, task_set_digest, seeds, output, headline, max_tokens,
           frozen_settings_sha256=None) -> dict:
    """Append one run record; the header is written first if the file is new or empty. The command is the process's
    own command line (for run_eval, the sampling command, not the scoring call it makes in-process)."""
    if used_for not in USES:
        raise SystemExit(f"used_for must be one of {USES}, got {used_for!r}")
    entry = {
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "command": shlex.join([Path(sys.argv[0]).name, *sys.argv[1:]]),
        "model": model,
        "model_revision": model_revision,
        "task_set_digest": task_set_digest,
        "seeds": seeds,
        "max_tokens": max_tokens,
        "output": str(output) if output is not None else None,
        "headline": headline,
        "used_for": used_for,
    }
    if frozen_settings_sha256:
        entry["frozen_settings_sha256"] = frozen_settings_sha256
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists() or path.stat().st_size == 0
    with path.open("a") as f:
        if fresh:
            f.write(json.dumps(HEADER) + "\n")
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry
