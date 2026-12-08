"""What a Modal launcher checks on this machine before it creates anything that bills.

Each check runs the competition/verilog checkout's own code in a subprocess of this interpreter, against the exact
files the container will receive: the isolation report must pass for every registered set
(`python3 -m eval.paid_requests`), and every sampling step of a plan must pass its own gate with --check-only (task
set, frozen settings, --max-requests, committed selection) without a server. The export has no git, so the launcher
first attests, from the git checkout, which committed files it carries unchanged (attest_committed).
"""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

MODAL_CLI = Path.home() / ".modal-venv" / "bin" / "modal"
# The files whose committed state the official and general checks ask git about (eval/frozen.committed_clean).
COMMITTED_FILES = ("eval/FROZEN_SETTINGS.json", "eval/general_selection.json")


def verify_isolation(verilog: Path, timeout: float | None = None) -> None:
    """SystemExit unless the isolation report in ``verilog`` passes for every registered set, within ``timeout``
    seconds when given."""
    try:
        run = subprocess.run([sys.executable, "-m", "eval.paid_requests"], cwd=verilog, capture_output=True,
                             text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise SystemExit("refused: the isolation check did not finish within the budget") from None
    if run.returncode != 0:
        raise SystemExit(f"refused before anything was rented: {(run.stdout + run.stderr).strip()[-800:]}")


def verify_steps(verilog: Path, steps: list[tuple[str, list[str]]]) -> None:
    """SystemExit unless every step's command passes with --check-only. A step is (label, argv); argv[0] is the
    container's interpreter and is replaced by this one; "{out}" becomes a scratch folder nothing is written to."""
    with tempfile.TemporaryDirectory(prefix="preflight-") as out:
        for label, argv in steps:
            command = [sys.executable, *(part.format(out=out) for part in argv[1:]), "--check-only"]
            run = subprocess.run(command, cwd=verilog, capture_output=True, text=True)
            if run.returncode != 0:
                raise SystemExit(f"refused before anything was rented: step {label}: "
                                 f"{(run.stdout + run.stderr).strip()[-800:]}")


def attest_committed(repo: Path, export: Path) -> dict:
    """Write <export>/.committed.json for the container's checks, which have no git: each of COMMITTED_FILES that is
    tracked and unchanged in the git checkout ``repo`` (its competition/verilog folder) and byte-identical in
    ``export`` is listed with its sha256. A file left out is refused there as uncommitted. Returns the attestation."""
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode != 0:
        raise SystemExit(f"refused before anything was rented: {repo} is not a git checkout")
    files = {}
    for rel in COMMITTED_FILES:
        tracked = subprocess.run(["git", "-C", str(repo), "ls-files", "--error-unmatch", rel], capture_output=True)
        status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--", rel], capture_output=True,
                                text=True)
        source, copy = repo / rel, export / rel
        if tracked.returncode == 0 and not status.stdout.strip() and copy.is_file() \
                and copy.read_bytes() == source.read_bytes():
            files[rel] = hashlib.sha256(copy.read_bytes()).hexdigest()
    attestation = {"commit": head.stdout.strip(), "files": files}
    (export / ".committed.json").write_text(json.dumps(attestation, indent=1) + "\n")
    return attestation


def verify_on_volume(volume: str, path: str, required=("config.json",)) -> None:
    """SystemExit unless ``path`` on the Modal volume ``volume`` lists every name in ``required`` (`modal volume ls`,
    which rents nothing)."""
    listed = subprocess.run([str(MODAL_CLI), "volume", "ls", volume, path], capture_output=True, text=True)
    names = set()
    if listed.returncode == 0:
        names = {Path(line.split()[0]).name for line in listed.stdout.splitlines() if line.strip()}
    missing = [name for name in required if name not in names]
    if missing:
        raise SystemExit(f"refused before anything was rented: {volume}:{path} lacks {missing}")


def verify_new_destination(path: Path) -> None:
    """SystemExit if ``path`` exists: results already downloaded are never overwritten."""
    if path.exists():
        raise SystemExit(f"{path} exists; results already downloaded are not overwritten")
