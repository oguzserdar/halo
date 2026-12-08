#!/usr/bin/env python3
"""Score sampled completions on an eval task set and report pass@1, compiled and simulated as counts with denominators.

  python3 eval/eval_pass1.py --used-for val data/eval/base.jsonl                        # one run
  python3 eval/eval_pass1.py --used-for val data/eval/base.jsonl data/eval/tuned.jsonl  # base vs tuned

The task set comes from the run's .settings.json (written by eval/sample_completions.py) and is reloaded and
verified here: its digest must equal the recorded one, so the prompts and benches are the ones that were sampled.
Accepted roles: eval (generated held-out families: the headline), hand-heldout (the 7 hand-written held-out tasks:
the only human-written eval), val (validation families, neither trained on nor in the official eval: training
decisions only) and eval-params (training families at held-out sizes: a diagnostic, never a headline).
A train-role set (train, hand-train) is refused: tasks the model may have trained on are not an eval.

Definitions (per run, n samples for each of T tasks, so N = T x n requested samples):
  pass@1     samples with reward 1.0 (every check passes) / N. With n samples per task this is the unbiased
             pass@1 estimator averaged over tasks (each task contributes n samples).
  compiled   samples that got past compilation (status ran or sim_fail) / N.
  simulated  samples that compiled and simulated to completion (status ran) / N.
  The denominator is always N, the same for base and tuned. A sample cut at max_tokens, a request that never
  returned and an unscored sample count as not passed, not compiled and not simulated, and each is listed so a large
  count is visible. Unscored should be rare: a simulator failure the design caused is scored (sim_fail, 0.0).
  wrong_ports  samples that compiled but whose ports differ from the spec (scored compile_fail, 0.0).
Results are reported per family, and per task when the set is small. Both runs must hold every MUST_MATCH setting
and agree on all of them; otherwise the script refuses to compare them. Every record must carry the request seed
derived from the run seed and the source of the recorded model. The exit status is non-zero when any requested
sample is unscored or missing: such a run is not a result. Each scored run appends a line to eval/RUNS.jsonl
(--used-for debug, val, official or gate).
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402
from eval import answers, frozen, runlog  # noqa: E402
from eval.answers import SEED_DERIVATION, request_seed  # noqa: E402
from tasksets import EVAL_ROLES, HAND, load_taskset, resolve_recorded  # noqa: E402

MUST_MATCH = (
    "prompt_version",
    "taskset_digest",
    "role",
    "tasks",
    "n",
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "repetition_penalty",
    "max_tokens",
    "seed",
    "seed_derivation",
    "chat_template_kwargs",
    "thinking",
)
TRUNCATION_FLAG_PCT = 1.0  # owner target: under 1% of returned answers cut at max_tokens
COLUMNS = ("pass", "compiled", "simulated", "wrong_ports", "unscored", "truncated", "missing")
PER_TASK_MAX = 24  # larger sets print the per-family table only
ROLE_NOTE = {
    "eval": "generated held-out families",
    "dev": "DEVELOPMENT ONLY: retired draw of held-out families, for max_tokens, prompt and thinking choices",
    "val": "validation families: neither trained on nor in the official eval; for training decisions only",
    "hand-heldout": "hand-written held-out tasks (the human-written eval)",
    "eval-params": "DIAGNOSTIC ONLY: training families at held-out sizes, never a headline number",
}


def recorded_taskset(path: Path):
    """(settings, task set) of a run: the task set named in its .settings.json, reloaded and verified (every item's
    hashes, the role, the digest and the task list); SystemExit on any mismatch. Nothing is scored here."""
    settings = json.loads(Path(str(path) + ".settings.json").read_text())
    name = settings.get("taskset")
    try:
        taskset = load_taskset(name if name in HAND else str(resolve_recorded(name)))
    except (ValueError, TypeError, OSError) as e:
        raise SystemExit(f"{path}: cannot load task set {name!r}: {e}") from None
    if taskset.role not in EVAL_ROLES or settings.get("role") != taskset.role:
        raise SystemExit(
            f"{path}: task set {taskset.name} has role {taskset.role} (settings say "
            f"{settings.get('role')}); only {sorted(EVAL_ROLES)} sets are evaluated"
        )
    if settings.get("taskset_digest") != taskset.digest:
        raise SystemExit(f"{path}: task set {taskset.name} changed since sampling (digest differs)")
    if settings.get("tasks") != taskset.ids:
        raise SystemExit(f"{path}: the task list differs from the task set {taskset.name}")
    return settings, taskset


def evaluate(path: Path):
    """(settings, task set, per-task counts, requested samples, returned samples); SystemExit on any mismatch."""
    settings, taskset = recorded_taskset(path)
    n = settings.get("n")
    if type(n) is not int or n < 1:
        raise SystemExit(f"{path}: n must be a positive integer")
    if settings.get("seed_derivation") != SEED_DERIVATION or type(settings.get("seed")) is not int:
        raise SystemExit(f"{path}: settings lack the run seed or use another seed derivation")
    if not settings.get("model"):
        raise SystemExit(f"{path}: settings lack the model")
    records = {}
    for line_no, s in answers.records(path):
        task = taskset.get(s.get("task")) if isinstance(s, dict) and isinstance(s.get("task"), str) else None
        if task is None:
            raise SystemExit(f"{path}:{line_no}: expected a record for a task of {taskset.name}")
        if s.get("spec_sha256") != task.spec_sha256:
            raise SystemExit(f"{path}:{line_no}: sampled from a different spec.md than {task.id} holds now")
        index = s.get("sample_index")
        if type(index) is not int or not 0 <= index < n:
            raise SystemExit(f"{path}:{line_no}: sample_index must be an integer in [0, {n})")
        if s.get("request_seed") != request_seed(settings["seed"], task.id, index):
            raise SystemExit(f"{path}:{line_no}: request_seed is not the one run seed {settings['seed']} derives")
        if s.get("source") != f"model:{settings['model']}":
            raise SystemExit(f"{path}:{line_no}: source {s.get('source')!r} is not the run's model {settings['model']}")
        slot = (task.id, index)
        if slot in records:
            raise SystemExit(f"{path}:{line_no}: duplicate sample {slot}")
        records[slot] = {"finish_reason": s.get("finish_reason"), "message": {"content": s["message"]["content"]}}

    per_task = defaultdict(lambda: defaultdict(int))
    for (task_id, _), s in records.items():
        t = per_task[task_id]
        t["attempted"] += 1
        if s.get("finish_reason") == "length":
            t["truncated"] += 1
            continue
        v = score.score(taskset.get(task_id).dir, s["message"]["content"])
        if v["reward"] is None:
            t["unscored"] += 1
            continue
        t["scored"] += 1
        t["compiled"] += v["status"] in ("ran", "sim_fail")
        t["wrong_ports"] += v.get("compiled") is True and v.get("interface_ok") is False
        t["simulated"] += v["status"] == "ran"
        t["pass"] += v["reward"] == 1.0
    for task_id in taskset.ids:
        per_task[task_id]["missing"] = n - per_task[task_id]["attempted"]
    return settings, taskset, per_task, len(taskset.tasks) * n, len(records)


def totals(per_task, ids=None):
    out = defaultdict(int)
    for task_id, t in per_task.items():
        if ids is None or task_id in ids:
            for k, v in t.items():
                out[k] += v
    return out


def _header(label):
    return f"   {label:24s} " + " ".join(f"{c:>11s}" for c in COLUMNS)


def _row(label, counts, denom):
    return f"   {label:24s} " + " ".join(f"{counts.get(c, 0):>5d}/{denom:<5d}" for c in COLUMNS)


def _truncation_pct(counts) -> float:
    return round(100 * counts.get("truncated", 0) / counts["attempted"], 2) if counts.get("attempted") else 0.0


def _truncation(label, counts) -> str:
    pct = _truncation_pct(counts)
    flag = f"   <-- TRUNCATION >= {TRUNCATION_FLAG_PCT:g}%" if pct >= TRUNCATION_FLAG_PCT else ""
    return f"{label:28s} {counts.get('truncated', 0)}/{counts.get('attempted', 0)} = {pct:.2f}%{flag}"


def show(name, settings, taskset, per_task, expected, got):
    n = settings["n"]
    print(f"== {name}: model {settings['model']}, task set {taskset.name} ({taskset.role}: {ROLE_NOTE[taskset.role]})")
    print(f"   {len(taskset.tasks)} tasks x n={n} = {expected} requested, {got} returned")
    families = defaultdict(list)
    for t in taskset.tasks:
        families[t.family].append(t.id)
    print(_header("family (tasks)"))
    for family in sorted(families):
        ids = set(families[family])
        print(_row(f"{family} ({len(ids)})", totals(per_task, ids), len(ids) * n))
    print("   truncation rate (finish_reason length / returned samples; owner target under 1%):")
    for family in sorted(families):
        print("   " + _truncation(family, totals(per_task, set(families[family]))))
    if len(taskset.tasks) <= PER_TASK_MAX:
        print(_header("task"))
        for task_id in taskset.ids:
            print(_row(task_id, per_task.get(task_id, {}), n))
    tot = totals(per_task)
    print(
        f"   pass@1 {tot['pass']}/{expected} = {tot['pass'] / expected:.3f}   compiled {tot['compiled']}/{expected} = "
        f"{tot['compiled'] / expected:.3f}   simulated {tot['simulated']}/{expected} = "
        f"{tot['simulated'] / expected:.3f}   unscored {tot['unscored']}   truncated {tot['truncated']}   "
        f"missing {expected - got}"
    )
    print("   " + _truncation("overall", tot))
    tot["expected"] = expected
    tot["truncation_pct"] = _truncation_pct(tot)
    return tot


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--used-for", choices=runlog.USES, required=True, help="recorded in eval/RUNS.jsonl")
    ap.add_argument("paths", nargs="+", type=Path, help="one run, or base and tuned")
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    paths = args.paths
    if not 1 <= len(paths) <= 2:
        sys.exit(__doc__)
    score.require_simulator()
    frozen_sha = []  # official runs (verified task set role eval) need frozen settings; checked before any scoring
    for p in paths:
        recorded, taskset = recorded_taskset(p)
        frozen_sha.append(frozen.check(recorded, taskset.role, args.used_for))
    runs = [evaluate(p) for p in paths]
    if len(runs) == 2:
        absent = sorted({k for k in MUST_MATCH for r in runs if k not in r[0]})
        if absent:
            sys.exit(f"refusing to compare: settings lack {absent}")
        diff = [k for k in MUST_MATCH if runs[0][0].get(k) != runs[1][0].get(k)]
        if diff:
            sys.exit(f"refusing to compare: settings differ in {diff}")
    prov = score.provenance()
    print("scored with", json.dumps(prov))
    for p, r in zip(paths, runs, strict=True):
        if r[0].get("provenance", {}).get("repo_commit") != prov["repo_commit"]:
            print(f"   note: {p.name} was sampled at repo commit {r[0].get('provenance', {}).get('repo_commit')}")
    tots = [show(p.name, *r) for p, r in zip(paths, runs, strict=True)]
    for p, r, tot, sha in zip(paths, runs, tots, frozen_sha, strict=True):
        settings, taskset = r[0], r[1]
        runlog.append(used_for=args.used_for, model=settings["model"], model_revision=settings.get("model_revision"),
                      task_set_digest=taskset.digest, seeds=[settings["seed"]], output=p,
                      max_tokens=settings.get("max_tokens"), frozen_settings_sha256=sha,
                      headline={k: tot[k] for k in ("expected", "pass", "compiled", "simulated", "unscored",
                                                    "truncated", "truncation_pct")} | {"missing": tot["expected"] - r[4]})
    if len(tots) == 2:
        a, b = tots
        print(
            f"== base -> tuned: pass@1 {a['pass']}/{a['expected']} -> {b['pass']}/{b['expected']}, "
            f"compiled {a['compiled']}/{a['expected']} -> {b['compiled']}/{b['expected']}, "
            f"simulated {a['simulated']}/{a['expected']} -> {b['simulated']}/{b['expected']}"
        )
    incomplete = [f"{p.name}: {t['unscored']} unscored, {t['expected'] - r[4]} missing"
                  for p, r, t in zip(paths, runs, tots, strict=True) if t["unscored"] or t["expected"] > r[4]]
    if incomplete:
        print("INCOMPLETE, not a result: " + "; ".join(incomplete), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
