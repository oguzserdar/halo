"""Step D (owner approved 3 Dec): can the public Halo image run our Verilog scorer, with Icarus fetched at run time?

`~/.modal-venv/bin/modal run modal_icarus.py`  (CPU only, 4 cores, 25-minute cap, about $0.11 at most)

In one container of halo:hopper-1.3.0 it (1) records the OS, Python and whether Icarus is already there, (2) installs
the distribution's iverilog with apt and runs the 24 tasks' bench check and planted controls with it, (3) builds the
pinned Icarus 13.0 from source (the version the benches were written against) and runs the same checks with it.
Results land in chip/d-results/<stamp>/.
"""

import os
import subprocess
from pathlib import Path

import modal
from paid_preflight import verify_isolation

SRC = Path.home() / "Documents/halo-nemotron-verilog"
IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
REMOTE = "/verilog"

image = modal.Image.from_registry(IMAGE).add_local_dir(
    SRC, REMOTE, ignore=["**/__pycache__/**", ".git/**", ".private/**", "**/.DS_Store", "data/generated/**"]
)
app = modal.App("halo-icarus-check", image=image.add_local_python_source("paid_preflight"))


def _sh(script: str, log: list[str], env_path: str | None = None) -> int:
    import os
    import time

    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    if env_path:
        env["PATH"] = env_path + ":" + env["PATH"]
    began = time.perf_counter()
    run = subprocess.run(["bash", "-c", script], cwd=REMOTE, capture_output=True, text=True, env=env)
    log.append(f"$ {script}\n{run.stdout[-6000:]}\n--- stderr ---\n{run.stderr[-3000:]}\n"
               f"exit {run.returncode}, {time.perf_counter() - began:.1f} s\n")
    return run.returncode


CHECKS = ("iverilog -V 2>&1 | head -1; which iverilog vvp; python3 gen_bench.py --check && "
          "python3 tests/run_controls.py 2>&1 | tail -15")


@app.function(cpu=4.0, memory=8192, timeout=25 * 60)
def check() -> dict[str, str]:
    out: dict[str, str] = {}
    log: list[str] = []
    _sh("cat /etc/os-release | head -3; id; python3 --version; which iverilog vvp || echo 'no icarus in image'; "
        "nproc", log)
    out["0-image.txt"] = "\n".join(log)

    log = []
    apt = _sh("apt-get update -qq && apt-get install -y -qq iverilog >/dev/null && apt-cache policy iverilog", log)
    if apt == 0:
        _sh(CHECKS, log)
    out["1-apt.txt"] = "\n".join(log)

    log = []
    build = _sh(
        "apt-get install -y -qq git autoconf gperf flex bison make g++ >/dev/null && "
        "git clone -q --depth 1 --branch v13_0 https://github.com/steveicarus/iverilog /tmp/iv && cd /tmp/iv && "
        "git log --oneline -1 && sh autoconf.sh >/dev/null 2>&1 && ./configure -q --prefix=/opt/iverilog13 && "
        "make -s -j4 >/dev/null 2>&1 && make -s install >/dev/null 2>&1 && /opt/iverilog13/bin/iverilog -V | head -1",
        log,
    )
    if build == 0:
        _sh(CHECKS, log, env_path="/opt/iverilog13/bin")
    out["2-v13-build.txt"] = "\n".join(log)
    return out


@app.local_entrypoint()
def main() -> None:
    # Nothing is created on Modal unless the reviewed checkout's isolation report passes for every registered set.
    verify_isolation(Path(os.environ["VERILOG_DIR"]))
    import datetime

    files = check.remote()
    dest = Path(__file__).parent / "d-results" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest.mkdir(parents=True)
    for name, text in files.items():
        (dest / name).write_text(text)
        print(f"===== {name}\n{text[-3500:]}")
    print(dest)
