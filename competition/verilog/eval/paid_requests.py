"""What every paid sampling entry point shares: the checks made before the first request, the one-writer lock on an
output, a single POST per attempt, and a dispatcher that keeps a bounded number of requests in flight.

Every POST is one attempt: nothing here retries, so the count of requests sent equals the count of slots tried, and a
failed slot is sent again only by repeating the command. The dispatcher writes each returned answer through the
caller's handler on its own thread, the only writer, before it starts another request.
"""

import argparse
import fcntl
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import isolation  # noqa: E402
from eval import frozen  # noqa: E402
from tasksets import load_taskset  # noqa: E402

ISOLATION_REPORT = ROOT / "data" / "isolation-report.json"
DEFAULT_MAX_ERRORS = 3  # failed requests after the probe before queued work is dropped
ERROR_BODY_CHARS = 500
MAX_BODY_BYTES = 64 << 20  # a chat completion at 16,384 tokens with token ids is a few MB


def verify_request_count(planned: int, max_requests: int | None, what: str) -> None:
    """SystemExit unless ``planned`` requests fit the operator's stated ``max_requests``."""
    if max_requests is None:
        raise SystemExit(f"{what}: --max-requests is required; state how many paid requests this run may send "
                         f"(it plans {planned})")
    if max_requests < 1 or planned > max_requests:
        raise SystemExit(f"{what}: plans {planned} requests, more than --max-requests {max_requests}; nothing sent")


def verify_isolation(taskset, report: Path) -> None:
    """SystemExit unless the isolation report passes for ``taskset`` at its current digest (hand sets included)."""
    try:
        isolation.verify_report(report, taskset)
    except (ValueError, OSError) as e:
        raise SystemExit(f"task set {taskset.name}: no passing isolation report for digest {taskset.digest[:16]} "
                         f"({e}); run isolation.py first") from None


def verify_all_sets(report: Path) -> None:
    """SystemExit unless the isolation report passes for the registry's whole roster now. verify_report checks every
    registered set whatever set it is asked about; hand-heldout is asked because it always loads."""
    verify_isolation(load_taskset("hand-heldout"), report)


def verify_taskset_run(taskset, settings: dict, used_for: str | None, report: Path, planned: int,
                       max_requests: int | None) -> None:
    """The gate of a run over a task set, before any request or server launch: the request count, frozen settings
    for an official run, and a passing isolation report."""
    verify_request_count(planned, max_requests, f"task set {taskset.name}")
    frozen.check(settings, taskset.role, used_for)
    verify_isolation(taskset, report)


@contextmanager
def output_lock(out: Path):
    """Hold an exclusive lock on <out>.lock for the block; SystemExit if another process holds it."""
    out.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(out) + ".lock", os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"{out} is being written by another process (lock {out}.lock held)") from None
        yield
    finally:
        os.close(fd)


def post(base_url: str, payload: bytes, timeout: float) -> bytes:
    """One POST to <base_url>/v1/chat/completions and its raw body. RuntimeError on any failure, never retried."""
    req = urllib.request.Request(base_url.rstrip("/") + "/v1/chat/completions", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as e:
        body = e.read(ERROR_BODY_CHARS).decode(errors="replace")
        e.close()
        raise RuntimeError(f"HTTP {e.code}: {body}") from None
    except (OSError, ValueError) as e:
        raise RuntimeError(f"{type(e).__name__}: {e}") from None
    if len(body) > MAX_BODY_BYTES:
        raise RuntimeError(f"response body over {MAX_BODY_BYTES} bytes; not read further")
    return body


def append_durably(f, line: str) -> None:
    f.write(line + "\n")
    f.flush()
    os.fsync(f.fileno())


def dispatch(jobs, send, handle, concurrency: int, max_errors: int, admit=None, *,
             stop_requested=None) -> tuple[int, bool]:
    """Send ``jobs`` (any iterable, pulled one at a time) with at most ``concurrency`` in flight. ``send(job)`` runs on
    a worker and returns its outcome; ``handle(job, outcome)`` runs on this thread, writes it and returns True for a
    failed request. After ``max_errors`` failures no new job starts. Returns (failures, whether jobs were left unsent
    because of them or of ``admit``); a job is taken from ``jobs`` only when it is about to be sent. ``admit(job)``,
    when given, is asked on this thread before each send: on False the job waits until a request in flight returns,
    and when none is in flight sending stops. ``stop_requested()``, when given, is asked on this thread before each
    job is taken: once True no new job starts, and every request in flight is handled as usual (a cooperative stop,
    reported as jobs left unsent only if one remains: the next job is looked at, never sent; so is the error limit's
    stop). On an interruption nothing new starts, every request in flight is
    waited for and handled, then the interruption propagates."""
    if concurrency < 1 or max_errors < 1:
        raise SystemExit(f"--concurrency and --max-errors must be at least 1 (got {concurrency}, {max_errors})")
    jobs = iter(jobs)
    errors, stopped, exhausted = 0, False, False
    inflight, pending = {}, None

    def look_ahead() -> None:  # on a stop, learn whether work remains; the job looked at is never sent
        nonlocal pending, exhausted
        if pending is None and not exhausted:
            pending = next(jobs, None)
            exhausted = pending is None
    with ThreadPoolExecutor(concurrency) as pool:
        try:
            while True:
                while not stopped and not exhausted and len(inflight) < concurrency:
                    if stop_requested is not None and stop_requested():
                        stopped = True
                        look_ahead()
                        break
                    job = pending if pending is not None else next(jobs, None)
                    pending = None
                    if job is None:
                        exhausted = True
                        break
                    if admit is not None and not admit(job):
                        pending = job
                        stopped = not inflight
                        break
                    inflight[pool.submit(send, job)] = job
                if not inflight:
                    break
                done, _ = wait(inflight, return_when=FIRST_COMPLETED)
                for fut in done:  # removed from inflight only once handled, so an interruption cannot drop it
                    if handle(inflight[fut], fut.result()):
                        errors += 1
                    del inflight[fut]
                if errors >= max_errors and not stopped:
                    stopped = True
                    look_ahead()
                    print(f"{errors} failed requests: no new request starts; waiting for {len(inflight)} in flight",
                          file=sys.stderr)
        except BaseException:
            failed_writes = []
            for fut, job in list(inflight.items()):
                try:
                    outcome = fut.result()
                except BaseException:  # noqa: BLE001 - a request that ended with the interruption returned nothing
                    continue
                try:
                    handle(job, outcome)
                except BaseException as e:  # noqa: BLE001 - keep writing the others, then report it
                    failed_writes.append(e)
            if failed_writes:
                raise RuntimeError(f"{len(failed_writes)} returned answers could not be written while stopping "
                                   f"(first: {failed_writes[0]!r})") from failed_writes[0]
            raise
    return errors, stopped and not exhausted


def main(argv=None) -> int:
    """`python3 -m eval.paid_requests [--isolation-report R]`: exit 0 only if the isolation report passes for every
    registered set now (for a launcher to check before it rents anything)."""
    ap = argparse.ArgumentParser(description=main.__doc__.splitlines()[0])
    ap.add_argument("--isolation-report", type=Path, default=ISOLATION_REPORT)
    verify_all_sets(ap.parse_args(argv).isolation_report)
    print("isolation: every registered set passes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
