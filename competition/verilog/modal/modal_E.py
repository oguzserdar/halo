"""Step E (owner approved 4 Dec, cap $13.50 across every attempt): the base model's answers for the task eval and the
general check.

`~/.modal-venv/bin/python modal_E.py <dollars left under the cap>`  (2 x H100 forced, 8 CPUs, 48 GiB)

The work runs in a Modal Sandbox, not a Modal Function: Halo's vLLM image sets its own PYTHONPATH and entrypoint, which
break Modal's in-container runtime, while a sandbox just runs `python3 e_job.py` on the image's own interpreter. A
sandbox runs once: it has no retries and no restarts, so a startup failure ends it. The launcher also stops it the
moment the job reports a stop, and when its runtime reaches the dollars left under the owner's cap. The time
limit is high on purpose: Modal bills seconds of runtime, and a limit that fires throws the paid run away. Answers land on the volume `halo-chip-e`.
"""

import datetime
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

import modal
from e_job import STEPS
from sample_job import BASE, verify_plan
from paid_preflight import attest_committed, verify_isolation, verify_new_destination, verify_steps

E_SRC = Path(os.environ["E_SRC"])  # a clean export of competition/verilog at the reviewed commit
HERE = Path(__file__).parent
LIMIT_MINUTES = 120
# Modal's published prices (modal.com/pricing, read 5 Dec): H100 SXM5 $0.001192/s per GPU; a Sandbox pays CPU and
# memory at the non-preemptible rates, 3x list: $0.00003942/core/s and $0.00000667/GiB/s.
DOLLARS_PER_SECOND = 2 * 0.001192 + 8 * 0.00003942 + 48 * 0.00000667

image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:vllm-0.32.0")
    .entrypoint([])  # the image's entrypoint is `vllm`, which would take the sandbox command as its arguments
    .add_local_dir(E_SRC, "/verilog")
    .add_local_file(HERE / "e_job.py", "/job/e_job.py")
    .add_local_file(HERE / "sample_job.py", "/job/sample_job.py")
    .add_local_file(HERE / "paid_preflight.py", "/job/paid_preflight.py")
)


def main() -> None:
    launched = time.time()  # the one budget clock: local checks, image build, startup and the job all count
    budget = float(sys.argv[1])  # read before any sandbox exists, so a bad argument costs nothing
    verify_plan(BASE, STEPS)  # every check below runs before anything is created on Modal
    if os.environ.get("E_REPO"):  # the git checkout E_SRC was exported from: official and general steps need it
        attest_committed(Path(os.environ["E_REPO"]), E_SRC)
    verify_isolation(E_SRC)
    verify_steps(E_SRC, STEPS)
    cap_seconds = budget / DOLLARS_PER_SECOND
    deadline = launched + cap_seconds
    stamp = f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    dest = HERE / "E-results"
    verify_new_destination(dest / stamp)
    app = modal.App.lookup("halo-chip-e", create_if_missing=True)
    volume = modal.Volume.from_name("halo-chip-e", create_if_missing=True)
    sb = modal.Sandbox.create(
        "bash", "-c", f"cd /verilog && exec /usr/bin/python3 -u /job/e_job.py /out/{stamp} {deadline:.0f}",
        app=app, image=image, gpu="H100!:2", cpu=8.0, memory=48 * 1024, timeout=LIMIT_MINUTES * 60,
        volumes={"/out": volume},
    )
    print(f"sandbox {sb.object_id} stamp {stamp}; cap ${budget:.2f} = {cap_seconds / 60:.1f} min", flush=True)

    def stop_at_cap() -> None:
        print("dollar cap reached: terminating the sandbox", flush=True)
        sb.terminate()

    watchdog = threading.Timer(max(0.0, deadline - time.time()), stop_at_cap)
    watchdog.daemon = True
    watchdog.start()
    try:
        for line in sb.stdout:
            print(line, end="", flush=True)
            if line.startswith("REPORT ") and json.loads(line[7:]).get("stopped"):
                print("job reported a stop: terminating the sandbox", flush=True)
                break
    finally:
        watchdog.cancel()
        sb.terminate()
        sb.wait(raise_on_termination=False)
        print("stderr tail:", sb.stderr.read()[-3000:], flush=True)
        print("returncode", sb.returncode, flush=True)
    dest.mkdir(exist_ok=True)
    got = subprocess.run([str(Path.home() / ".modal-venv/bin/modal"), "volume", "get", "halo-chip-e", stamp,
                          str(dest)], check=False)
    if got.returncode != 0:
        raise SystemExit(f"download of {stamp} failed (exit {got.returncode}); the answers stay on the volume "
                         f"halo-chip-e under {stamp}: fetch them again, do not rerun the job")
    print(dest / stamp)
    if sb.returncode != 0:
        raise SystemExit(f"the job did not finish every step (exit {sb.returncode}); see {dest / stamp}/report.json")


if __name__ == "__main__":
    main()
