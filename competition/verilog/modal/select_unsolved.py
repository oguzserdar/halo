#!/usr/bin/env python3
"""The questions of a task set that Lightning has never passed, from the raw verdicts, for the extra tries (owner,
6 Dec: "4 more tries only on the questions with 0 passes ... whatever is still unsolved after that gets the gptoss
fallback").

    python3 select_unsolved.py --tasks items/train-seed1 [--stepf-manifest <v3full manifest>] \
        [--stepf-completions <step F jsonl>] --nebius-verdicts <lightning.jsonl.verdicts.jsonl> [...] --out <json>

A question counts as passed when any of Lightning's own answers to it scored a full pass as written: a step-F
answer the builder scored (the v3full manifest's completions, reward 1.0), a step-F answer the builder dropped
unscored for any reason but a cut turn (re-scored here from its record, the answer after </think>), or a Nebius
answer whose sampler verdict is a full pass (every slot's latest verdict, answers the export later dropped included).
Repair rows do not count: a question passed only after the declaration fix still gets the extra tries. The output
lists the unpassed task ids (sorted) with the counts behind them; it is the --task-ids file nebius_lightning.py takes.
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

VERILOG = Path(os.environ.get("VERILOG_DIR", Path(__file__).resolve().parent.parent / "wt" / "chip-merge" /
                              "competition" / "verilog"))
sys.path.insert(0, str(VERILOG))
import score  # noqa: E402
from tasksets import load_taskset  # noqa: E402

UNSCORABLE = ("dropped_truncated", "dropped_finish_reason")  # a cut turn has no whole answer
STEPF_SOURCE = "model:nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"  # step F's vLLM records
NEBIUS_MODEL = "nvidia/Nemotron-3_5-Lightning"  # Nebius's serving name for the same weights


def stepf_passed(manifest: Path, completions: Path, taskset) -> tuple[set, dict]:
    """(tasks with a full pass, counts) from the builder's per-completion verdicts, re-scoring unscored drops."""
    built = json.loads(manifest.read_text())
    # The manifest must describe exactly this completions file (a pilot manifest with the full file would read most
    # answers as absent), and cover every slot of every question of the set.
    sources = [src["run"] for src in built["summary"]["sources"] if src.get("origin") == "base"]
    digest = hashlib.sha256(completions.read_bytes()).hexdigest()
    if [src.get("completions_sha256") for src in sources] != [digest]:
        raise SystemExit(f"{manifest} was not built from {completions} alone (completions_sha256 differs)")
    entries = built["completions"]
    missing = set(taskset.ids) - {e["task"] for e in entries}
    if missing:
        raise SystemExit(f"{manifest} holds no answer for {len(missing)} questions of the set: not this set's step F")
    others = {e.get("source") for e in entries} - {STEPF_SOURCE}
    if others:  # a teacher's pass is never Lightning's
        raise SystemExit(f"{manifest}: completions from {sorted(map(str, others))}; give a manifest of step F only")
    passed = {e["task"] for e in entries if e.get("reward") == 1.0}
    rescore = {e["completion_id"] for e in entries
               if str(e.get("status", "")).startswith("dropped_") and e["status"] not in UNSCORABLE}
    found = {}
    with completions.open() as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("completion_id") in rescore:
                found[rec["completion_id"]] = found.get(rec["completion_id"], 0) + 1
                if found[rec["completion_id"]] > 1:
                    raise SystemExit(f"{completions}: {rec['completion_id']} appears twice")
                if rec.get("source") != STEPF_SOURCE:
                    raise SystemExit(f"{completions}: {rec['completion_id']} is from {rec.get('source')!r}")
                text = rec.get("emitted_text")
                if not isinstance(text, str):  # no sampled ids: the message's own answer
                    content = (rec.get("message") or {}).get("content") or ""
                    text = content if "</think>" in content else f"</think>{content}"
                if "</think>" not in text:
                    continue
                verdict = score.score(taskset.get(rec["task"]).dir, text.split("</think>", 1)[1].rstrip())
                if verdict.get("status") == "unscored":
                    raise SystemExit(f"the scorer could not score {rec['completion_id']}: {verdict.get('reason')}")
                if verdict.get("reward") == 1.0:
                    passed.add(rec["task"])
    if set(found) != rescore:
        raise SystemExit(f"{completions} lacks {sorted(rescore - set(found))[:5]}: the dropped answers to re-score")
    return passed, {"stepf_answers": len(entries), "stepf_rescored_drops": len(found)}


def nebius_passed(verdicts: Path) -> tuple[set, dict]:
    """(tasks with a full pass, counts) from a Nebius sampler's verdicts file, each slot's latest verdict (error lines
    for failed requests skipped)."""
    latest = {}
    for line in verdicts.open():
        r = json.loads(line)
        if r.get("model") != NEBIUS_MODEL:
            raise SystemExit(f"{verdicts}: a line from {r.get('model')!r}, not Lightning on Nebius")
        if "verdict" in r:  # an error line (a failed request) is no verdict and never hides one
            latest[(r["task"], r["sample_index"])] = r
    passed = {t for (t, _), r in latest.items()
              if (r.get("verdict") or {}).get("status") == "ran" and (r.get("verdict") or {}).get("reward") == 1.0}
    per_task = {}
    for (t, _) in latest:
        per_task[t] = per_task.get(t, 0) + 1
    return passed, {"slots": len(latest), "verdicts_per_task": per_task}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", required=True, help="the task set (items/train-seed1, items-pool/train-seed11)")
    ap.add_argument("--task-ids", type=Path, help="only these questions of the set (a pool720.json-style list)")
    ap.add_argument("--stepf-manifest", type=Path)
    ap.add_argument("--stepf-completions", type=Path)
    ap.add_argument("--nebius-verdicts", type=Path, action="append", default=[],
                    help="each an independent sampling run (its slots' latest verdicts), the first round first; at "
                         "least one")
    ap.add_argument("--no-stepf", action="store_true", help="a task set step F never sampled (the pool)")
    ap.add_argument("--tries", type=int, default=4, help="the first round's tries per question (Nebius)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; not overwritten")
    if (a.stepf_manifest is None) != (a.stepf_completions is None) or (a.stepf_manifest is None) != a.no_stepf:
        raise SystemExit("give --stepf-manifest and --stepf-completions together, or --no-stepf for a set step F "
                         "never sampled: missing evidence must never read as no pass")
    if not a.nebius_verdicts:
        raise SystemExit("give the Nebius run's --nebius-verdicts")
    taskset = load_taskset(str(VERILOG / a.tasks) if not Path(a.tasks).is_absolute() else a.tasks)
    ids = set(taskset.ids)
    if a.task_ids:
        chosen = json.loads(a.task_ids.read_text())
        chosen = set(chosen["tasks"] if isinstance(chosen, dict) else chosen)
        if chosen - ids:
            raise SystemExit(f"{len(chosen - ids)} of --task-ids are not in {a.tasks}")
        ids = chosen
    passed, counts = set(), {}
    if a.stepf_manifest:
        got, c = stepf_passed(a.stepf_manifest, a.stepf_completions, taskset)
        passed |= got
        counts.update(c, stepf_tasks_passed=len(got & ids))
    for v in a.nebius_verdicts:
        got, c = nebius_passed(v)
        unknown = {t for t in got} - set(taskset.ids)
        if unknown:
            raise SystemExit(f"{v}: {len(unknown)} passed tasks are not in {a.tasks}")
        passed |= got
        counts[str(v)] = {"slots": c["slots"], "tasks_passed": len(got & ids)}
        if v == a.nebius_verdicts[0]:  # the first run given is the first round
            first_round = c["verdicts_per_task"]
    unsolved = sorted(ids - passed)
    families = {}
    for t in unsolved:
        families[taskset.get(t).family] = families.get(taskset.get(t).family, 0) + 1
    short = {t: first_round.get(t, 0) for t in unsolved if first_round.get(t, 0) < a.tries}
    out = {"tasks": unsolved, "taskset": a.tasks, "questions": len(ids), "passed": len(ids & passed),
           "first_round_incomplete": short,  # unsolved with fewer than --tries verdicts in the first Nebius run
           "unsolved": len(unsolved), "unsolved_per_family": dict(sorted(families.items())), "sources": counts,
           "note": "questions in first_round_incomplete are selected too: their extra tries also stand in for the "
                   "first-round tries that got no answer",
           "rule": "no full pass as written among Lightning's own answers (step F scored or re-scored drops; Nebius "
                   "sampler verdicts); repair rows do not count"}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "tasks"}, indent=1))


if __name__ == "__main__":
    main()
