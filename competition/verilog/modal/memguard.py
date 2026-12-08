"""Run a command and kill its whole process tree when it passes a memory, time or disk limit.

Usage: python3 memguard.py <limit GB> <command...>
Environment: MEMGUARD_MAX_MINUTES (wall limit, default none), MEMGUARD_MIN_FREE_GB (default 5) checked on every path in
MEMGUARD_DISK_PATHS (colon-separated, default "/" plus the working directory), MEMGUARD_MAX_BLIND (default 10).
Any monitoring failure (ps missing, slow, failing or malformed; a disk query error) counts as a blind reading, and
MEMGUARD_MAX_BLIND blind readings in a row kill the tree. The tree is killed on every exit path of this monitor,
including an error or SIGINT/SIGTERM, and the monitor waits until no descendant is left. Exit 137 when it kills.
Processes are identified by (pid, start time), so a reused pid is never counted or signalled. Limit: a child that a
process starts in a new session and abandons before the first snapshot that sees it (a few milliseconds) is invisible;
the generator and isolation tools wait for all their workers, so they never do this.
"""

import os
import shutil
import signal
import subprocess
import sys
import time

POLL_SECONDS = 0.2
PS_TIMEOUT_SECONDS = 2
limit_bytes = float(sys.argv[1]) * 1024**3
max_seconds = float(os.environ.get("MEMGUARD_MAX_MINUTES", "inf")) * 60
min_free_bytes = float(os.environ.get("MEMGUARD_MIN_FREE_GB", "5")) * 1024**3
max_blind = int(os.environ.get("MEMGUARD_MAX_BLIND", "10"))
disk_paths = os.environ.get("MEMGUARD_DISK_PATHS", f"/:{os.getcwd()}").split(":")


def tree(root: tuple[int, str], seen: frozenset = frozenset()) -> dict[tuple[int, str], int]:
    """(pid, start time) -> resident bytes for root, every process in seen still alive with the SAME start time
    (orphans re-parented after the root exits; a reused pid has another start time and is never ours) and all their
    descendants, followed by parent pid so a child in its own session or process group is still counted. root's start
    time may be "" before it is first read. Raises on any ps failure, timeout or malformed row."""
    run = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss=,lstart="], capture_output=True, text=True,
                         timeout=PS_TIMEOUT_SECONDS)
    if run.returncode != 0 or not run.stdout.strip():
        raise RuntimeError(f"ps exit {run.returncode}")
    children, info = {}, {}
    for line in run.stdout.splitlines():
        pid, ppid, kb, *start = line.split()
        if len(start) != 5:
            raise ValueError(f"malformed ps row: {line!r}")
        pid, ppid = int(pid), int(ppid)
        children.setdefault(ppid, []).append(pid)
        info[pid] = (" ".join(start), int(kb) * 1024)
    found, todo = {}, [root, *seen]
    while todo:
        pid, start = todo.pop()
        if pid not in info or (start and info[pid][0] != start) or (pid, info[pid][0]) in found:
            continue
        found[(pid, info[pid][0])] = info[pid][1]
        todo.extend((child, info[child][0]) for child in children.get(pid, []) if child in info)
    return found


def kill_tree(root: tuple[int, str], known: set) -> None:
    """SIGKILL root and every descendant whose (pid, start time) is still current, until none is left (at most 10 s).
    Without a usable ps reading nothing but the root pid and its own process group is signalled."""
    deadline = time.monotonic() + 10
    while True:
        try:
            members = {pid for pid, _ in tree(root, frozenset(known))}
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
            members = {root[0]} if proc.poll() is None else set()
        alive = False
        group_leader_alive = root[0] in members  # tree() matched the root's own (pid, start time)
        for pid in members:
            try:
                os.kill(pid, signal.SIGKILL)
                alive = True
            except (ProcessLookupError, PermissionError):
                pass
        if group_leader_alive:  # a reused number is never signalled as a group
            try:
                os.killpg(root[0], signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        if not alive or time.monotonic() > deadline:
            return
        time.sleep(0.1)


def on_signal(signum, _frame):
    raise KeyboardInterrupt(f"signal {signum}")


signal.signal(signal.SIGTERM, on_signal)
tree((os.getpid(), ""))  # preflight before spawning: a monitor that cannot read ps must not run the command at all
if min(shutil.disk_usage(p).free for p in disk_paths) < min_free_bytes:
    sys.exit(f"MEMGUARD: not started: free disk under {min_free_bytes / 1e9:.1f} GB on {disk_paths}")
proc = subprocess.Popen(sys.argv[2:], start_new_session=True)
began, peak, blind, seen, reason = time.monotonic(), 0, 0, set(), None
root = (proc.pid, "")
try:
    while True:
        try:
            members = tree(root, frozenset(seen))
            free = min(shutil.disk_usage(p).free for p in disk_paths)
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            blind += 1
            if blind >= max_blind:
                reason = f"{blind} monitoring failures in a row ({error})"
                break
        else:
            blind = 0
            seen = set(members)  # only live processes; dead identities are dropped, so the set stays bounded
            root = next((m for m in members if m[0] == proc.pid), root)
            rss = sum(members.values())
            peak = max(peak, rss)
            if rss > limit_bytes:
                reason = f"memory {rss / 1e9:.2f} GB over the {limit_bytes / 1e9:.2f} GB limit"
                break
            if free < min_free_bytes:
                reason = f"free disk {free / 1e9:.1f} GB under the {min_free_bytes / 1e9:.1f} GB floor"
                break
            if proc.poll() is not None and all(pid == proc.pid for pid, _ in members):
                break  # root exited and no descendant is left
        if time.monotonic() - began > max_seconds:
            reason = f"wall time over {max_seconds / 60:.0f} min"
            break
        time.sleep(POLL_SECONDS)
except BaseException as error:  # includes a preflight failure, KeyboardInterrupt and SIGTERM
    reason = f"monitor stopped: {error!r}"
finally:
    if reason is not None or proc.poll() is None:
        kill_tree(root, seen)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        reason = (reason or "") + "; root did not exit 30 s after SIGKILL"
if reason is not None:
    print(f"MEMGUARD: killed: {reason}; peak {peak / 1e9:.3f} GB", file=sys.stderr)
    sys.exit(137)
print(f"MEMGUARD: exit {proc.returncode}, peak {peak / 1e9:.3f} GB", file=sys.stderr)
sys.exit(proc.returncode)
