#!/usr/bin/env python3
"""Re-score every SFT row's own answer, locally, before a training plan is made (Astra, intake round 2, item 2).

    python3 verify_row_passes.py --rows <rows.jsonl> --manifest <manifest.json> --out <report.json> [--workers N]

The render gate checks that each row is its source record's turn; this checks, independently of every manifest field
but the task id, that the text the row trains passes. For each row: the manifest's task (a merged manifest: the
part's task set) must be the one whose prompt the row's own user turn is (prompts.task_messages), and the row's last
assistant turn, after its last </think> when thinking on, must score a full pass with score.py (reward 1.0, every
check passed). Each completion gives at most one row, and with --max-base-per-question / --max-teacher-per-question a
question holds at most that many rows of Lightning's own passes (base, base-nebius) / of a teacher (repairs are
uncapped). With --teacher-model and --teacher-tasks, every teacher row is that model's and on a question of that
list (the questions Lightning never passed, select_unsolved.py's output). Each input is read once and the sha256 recorded is of the very bytes parsed. The report binds the rows'
and the manifest's sha256 and the caps; make_sft_plan.py refuses a v5 plan without a report of zero failures for the
very rows it pins. Exit 1 on any failure."""

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402
from prompts import task_messages  # noqa: E402
from tasksets import load_taskset  # noqa: E402


def row_tasks(manifest: dict) -> list:
    """(task set name, manifest row line) per row, in row order: one builder's manifest, or a merged one's parts."""
    if "parts" in manifest:
        out = []
        for part in manifest["parts"]:
            name = (part.get("summary") or {}).get("taskset")
            out += [(name, m) for m in sorted(part["rows"], key=lambda m: m["row"])]
        return out
    name = (manifest.get("summary") or {}).get("taskset")
    return [(name, m) for m in sorted(manifest["rows"], key=lambda m: m["row"])]


def answer_of(row: dict, thinking: bool) -> str | None:
    msgs = row.get("prompt") or []
    if not msgs or msgs[-1].get("role") != "assistant" or not isinstance(msgs[-1].get("content"), str):
        return None
    content = msgs[-1]["content"]
    if thinking:
        if "</think>" not in content:
            return None
        content = content.rsplit("</think>", 1)[1]
    return content


def check(job) -> dict | None:
    """None when row ``i`` passes, else its failure."""
    i, task_dir, answer = job
    verdict = score.score(task_dir, answer)
    if verdict["reward"] == 1.0 and verdict["passed"] == verdict["total"]:
        return None
    return {"row": i, "why": f"scores {verdict['status']} {verdict['passed']}/{verdict['total']}"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-base-per-question", type=int)
    ap.add_argument("--max-teacher-per-question", type=int)
    ap.add_argument("--teacher-model", help="the only teacher model a row may come from (openai/gpt-oss-120b)")
    ap.add_argument("--teacher-tasks", type=Path, help="JSON with a 'tasks' list: the only questions a teacher row "
                                                       "may be on")
    a = ap.parse_args()
    inputs = [p for p in (a.rows, a.manifest, a.teacher_tasks) if p is not None]
    if a.out.exists() and any(a.out.samefile(p) for p in inputs):  # samefile: case-folding filesystems alias names
        raise SystemExit(f"--out {a.out} would overwrite an input")
    if (a.teacher_model is None) != (a.teacher_tasks is None):
        raise SystemExit("give --teacher-model and --teacher-tasks together")
    teacher_bytes = a.teacher_tasks.read_bytes() if a.teacher_tasks else None
    teacher_tasks = set(json.loads(teacher_bytes)["tasks"]) if teacher_bytes else None
    rows_bytes, manifest_bytes = a.rows.read_bytes(), a.manifest.read_bytes()  # hashed and parsed from these alone
    manifest = json.loads(manifest_bytes)
    thinking = bool((manifest.get("summary") or {}).get("thinking"))
    rows = [json.loads(line) for line in rows_bytes.decode().splitlines()]
    lines = row_tasks(manifest)
    failures, jobs, sets = [], [], {}
    if len(lines) != len(rows):
        failures.append({"row": None, "why": f"the manifest lists {len(lines)} rows, the file holds {len(rows)}"})
    seen, per_question = {}, {}
    caps = {"base": a.max_base_per_question, "teacher": a.max_teacher_per_question}
    for i, (name, line) in enumerate(lines):
        cid = line.get("completion_id")
        if cid in seen:
            failures.append({"row": i, "why": f"completion {cid} also gives row {seen[cid]}"})
        seen.setdefault(cid, i)
        kind = {"base": "base", "base-nebius": "base", "teacher": "teacher"}.get(line.get("origin"))
        if kind == "teacher" and teacher_tasks is not None and (
                line.get("source") != f"model:{a.teacher_model}" or line.get("task") not in teacher_tasks):
            failures.append({"row": i, "why": f"teacher row from {line.get('source')!r} on {line.get('task')}: only "
                                              f"{a.teacher_model} on a question Lightning never passed"})
        if kind:
            key = (name, line.get("task"), kind)
            per_question[key] = per_question.get(key, 0) + 1
            if caps[kind] is not None and per_question[key] == caps[kind] + 1:
                failures.append({"row": i, "why": f"question {line.get('task')} has more than {caps[kind]} {kind} rows"})
    lightning = {(name, line.get("task")) for name, line in lines if line.get("origin") in ("base", "base-nebius")}
    for i, (name, line) in enumerate(lines):  # a question with a pass of Lightning's own gets no teacher (a repair may)
        if line.get("origin") == "teacher" and (name, line.get("task")) in lightning:
            failures.append({"row": i, "why": f"teacher row on {line.get('task')}, which has a row of Lightning's own"})
    for i, (row, (name, line)) in enumerate(zip(rows, lines)):
        if name not in sets:
            sets[name] = load_taskset(name)
        task = sets[name].get(line.get("task"))
        if task is None:
            failures.append({"row": i, "why": f"task {line.get('task')!r} is not in {name}"})
            continue
        if (row.get("prompt") or [])[:-1] != task_messages(task):
            failures.append({"row": i, "why": f"its user turn is not task {task.id}'s prompt"})
            continue
        answer = answer_of(row, thinking)
        if answer is None:
            failures.append({"row": i, "why": "no assistant answer"})
            continue
        jobs.append((i, task.dir, answer))
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        failures += [f for f in pool.map(check, jobs, chunksize=8) if f]
    report = {"rows_sha256": hashlib.sha256(rows_bytes).hexdigest(),
              "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "rows": len(rows), "caps": caps,
              "teacher": None if teacher_bytes is None else {
                  "model": a.teacher_model, "tasks": len(teacher_tasks),
                  "tasks_sha256": hashlib.sha256(teacher_bytes).hexdigest()},
              "scored": len(jobs), "failures": sorted(failures, key=lambda f: (f["row"] is None, f["row"] or 0))}
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "failures"} | {"failures": len(failures)}))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
