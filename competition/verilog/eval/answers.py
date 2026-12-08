"""Reading a sampler answers file (<out> of eval/sample_completions.py) line by line, never whole.

The request seed of each slot is derived here (SEED_DERIVATION), so the sampler, the scorer, the frozen-settings
check and the training intake agree on it. A record marked "token_ids_missing" is a returned answer whose token ids
the server did not send: its slot is answered (it was paid for), and the training intake drops it.
"""

import hashlib
import json
import os
from pathlib import Path

SEED_DERIVATION = "sha256('<run_seed>:<task_id>:<sample_index>')[:8] big-endian mod 2**31"
CHUNK = 1 << 16


def request_seed(run_seed: int, task_id: str, sample_index: int) -> int:
    """The request seed of one sample; see SEED_DERIVATION."""
    digest = hashlib.sha256(f"{run_seed}:{task_id}:{sample_index}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 2**31


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def records(path: Path):
    """(line number, record) for every non-blank line of a JSONL file, read one line at a time."""
    with open(path, "rb") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                yield line_no, json.loads(line)


def move_torn_tail(path: Path) -> bool:
    """Repair a last line without its final newline: a complete JSON record only gets the newline; anything else is
    copied to <path>.torn, synced, and only then cut from ``path``. Reads only the tail of the file. True if a tail
    was moved."""
    with open(path, "r+b") as f:
        end = f.seek(0, 2)
        if end == 0:
            return False
        f.seek(end - 1)
        if f.read(1) == b"\n":
            return False
        pos = end
        cut = 0
        while pos > 0:
            start = max(0, pos - CHUNK)
            f.seek(start)
            block = f.read(pos - start)
            at = block.rfind(b"\n")
            if at >= 0:
                cut = start + at + 1
                break
            pos = start
        f.seek(cut)
        tail = f.read(end - cut)
        try:
            complete = isinstance(json.loads(tail), dict)
        except ValueError:
            complete = False
        if complete:
            f.seek(end)
            f.write(b"\n")
            f.flush()
            os.fsync(f.fileno())
            return False
        with open(str(path) + ".torn", "ab") as torn:
            torn.write(tail + b"\n")
            torn.flush()
            os.fsync(torn.fileno())
        f.truncate(cut)
        f.flush()
        os.fsync(f.fileno())
    return True


def answered_slots(path: Path, settings: dict, taskset) -> set:
    """The (task, sample index) slots answered in ``path``; SystemExit when a record does not belong to the run
    ``settings`` describe (its task list, n and seed) or a slot is answered twice."""
    tasks = set(settings["tasks"])
    answered = set()
    for line_no, rec in records(path):
        task = taskset.get(rec.get("task")) if isinstance(rec, dict) else None
        index = rec.get("sample_index") if task is not None else None
        if task is None or task.id not in tasks or rec.get("spec_sha256") != task.spec_sha256 \
                or type(index) is not int or not 0 <= index < settings["n"] \
                or rec.get("request_seed") != request_seed(settings["seed"], task.id, index):
            raise SystemExit(f"{path}:{line_no}: a record that does not belong to this run's task set and seed")
        message = rec.get("message")
        if rec.get("source") != f"model:{settings['model']}" or not isinstance(message, dict) \
                or not isinstance(message.get("content"), str):
            raise SystemExit(f"{path}:{line_no}: not an answer of {settings['model']} with string content")
        if (task.id, index) in answered:
            raise SystemExit(f"{path}:{line_no}: sample {index} of {task.id} is answered twice")
        answered.add((task.id, index))
    return answered
