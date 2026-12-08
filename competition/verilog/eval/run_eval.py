"""Sample an eval task set and score one model at one decoding seed.

--tasks (required) is hand-heldout or a generate.py output folder of an eval role. --seed is the decoding seed only:
generated items carry their own generation seed, so the two are independent. --model-revision names what is served
(and is passed to vLLM as --revision for a hub model) and --used-for (debug, val, official) says what the run is for;
both go to eval/RUNS.jsonl. Every check that needs no server (the sampler's gate, the output lock and the settings
match) runs before vLLM is launched. Answers are kept at --out, by default data/eval/<set>-<model>-seed<seed>.jsonl,
so a rerun resumes. The exit status is non-zero if any request failed or any sample is unscored."""

import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager, nullcontext
from pathlib import Path

import score
from eval import eval_pass1, paid_requests, runlog, sample_completions
from tasksets import EVAL_ROLES, load_taskset

ANSWERS_DIR = Path(__file__).resolve().parent.parent / "data" / "eval"


def wait_for_server(proc, url, model):
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise SystemExit(f"vLLM exited during startup (status {proc.returncode}); see its log above")
        try:
            with urllib.request.urlopen(url + "/v1/models", timeout=2) as response:
                if any(entry["id"] == model for entry in json.load(response)["data"]):
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass  # vLLM is still loading the checkpoint.
        time.sleep(1)
    raise SystemExit(f"timed out waiting for vLLM to serve {model} at {url}")


@contextmanager
def serve(model, revision=None, isolation_report=paid_requests.ISOLATION_REPORT):
    """A vLLM server for ``model`` on a free local port, pinned to the hub ``revision`` when one is given. Refused
    before it starts unless ``isolation_report`` passes for every registered set."""
    paid_requests.verify_all_sets(isolation_report)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    command = ["vllm", "serve", model, "--served-model-name", model, "--host", "127.0.0.1", "--port", str(port),
               "--tensor-parallel-size", "2", "--mamba-ssm-cache-dtype", "float32", "--reasoning-parser", "nemotron_v3",
               "--trust-remote-code"]  # agent-docs/models/nemotron-h.md: the boot fails without it
    if revision:
        command += ["--revision", revision]
    try:
        proc = subprocess.Popen(command, stdout=sys.stderr)
    except FileNotFoundError:
        raise SystemExit("vllm missing from PATH. Provide vLLM for local serving or use --base-url.") from None
    try:
        wait_for_server(proc, url, model)
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sample_completions.add_sampling_options(ap)
    ap.add_argument("--base-url", help="root URL of an existing OpenAI-compatible server (default: launch vLLM)")
    ap.add_argument("--tasks", required=True, help="hand-heldout or a generate.py folder of an eval role")
    ap.add_argument("--seed", required=True, type=int,
                    help="decoding seed; each request seed derives from it, the task id and the sample index")
    ap.add_argument("--n", type=int, default=16, help="samples per task (default: 16)")
    ap.add_argument("--out", type=Path, help="answers JSONL (default data/eval/<set>-<model>-seed<seed>.jsonl)")
    ap.add_argument("--used-for", choices=[u for u in runlog.USES if u != "gate"], required=True)
    ap.add_argument("--check-only", action="store_true",
                    help="run the gate (isolation, frozen settings, request count), then stop: nothing is served")
    args = ap.parse_args(argv)
    args.task_limit = None
    score.require_simulator()
    try:
        taskset = load_taskset(args.tasks)
    except ValueError as e:
        raise SystemExit(f"task set {args.tasks}: {e}") from None
    if taskset.role not in EVAL_ROLES:
        raise SystemExit(f"task set {taskset.name} has role {taskset.role}; only {sorted(EVAL_ROLES)} are evaluated")
    args.out = args.out or ANSWERS_DIR / (f"{taskset.name.replace('/', '_')}-{Path(args.model).name}"
                                          f"-seed{args.seed}.jsonl")
    hub_revision = None if Path(args.model).is_dir() else args.model_revision
    plan = sample_completions.prepare(args)  # the gate, before any server starts
    if args.check_only:
        print(f"task set {taskset.name}: {len(plan.tasks) * args.n} requests at most; checks passed, nothing served")
        return 0
    with paid_requests.output_lock(args.out):
        sample_completions.resume(args, plan)
        if not plan.jobs:  # fully answered: nothing to serve or send
            status = sample_completions.send(args, plan, None)
        else:
            endpoint = (nullcontext(args.base_url) if args.base_url
                        else serve(args.model, hub_revision, args.isolation_report))
            with endpoint as base_url:
                status = sample_completions.send(args, plan, base_url)
    print(f"Evaluation seed {args.seed}, task set {taskset.name} ({taskset.role}, digest {taskset.digest[:16]}); "
          f"answers kept in {args.out}")
    scored = eval_pass1.main(["--used-for", args.used_for, str(args.out)])
    return status or scored


if __name__ == "__main__":
    sys.exit(main())
