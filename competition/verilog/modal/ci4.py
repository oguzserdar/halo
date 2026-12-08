"""Multi-sample pass@1 with a paired bootstrap interval against a reference model.

Usage: python3 ci4.py --verilog <competition/verilog> --ref base_s1234.jsonl base_s1235.jsonl ... \
                      --model NAME s1234.jsonl s1235.jsonl ... [--model NAME2 ...]
Each file is one sampler run (one answer per task) over the same task set. A task's score is its mean pass over the
model's files; pass@1 is the mean over tasks. The difference to the reference is paired by task, and its 95% interval
comes from 10,000 bootstrap resamples of tasks (seed 0). Answers are scored with score.score (content only; an
answer with no content, e.g. cut at max_tokens, fails), matching eval/eval_pass1.py.
"""

import argparse
import json
import os
import random
import statistics
import sys
from pathlib import Path

RESAMPLES = 10_000


def passes(path: Path, score) -> dict[str, bool]:
    out = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        content = (r.get("message") or {}).get("content") or ""
        out[r["task"]] = bool(content) and score.score(r["task_dir"], content).get("reward") == 1.0
    return out


def per_task(files: list[Path], score) -> dict[str, float]:
    runs = [passes(f, score) for f in files]
    tasks = set(runs[0])
    if any(set(r) != tasks for r in runs):
        raise SystemExit("the files do not cover the same tasks")
    return {t: sum(r[t] for r in runs) / len(runs) for t in tasks}


def interval(ref: dict[str, float], model: dict[str, float]) -> tuple[float, float, float]:
    tasks = sorted(ref)
    diffs = [model[t] - ref[t] for t in tasks]
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(RESAMPLES))
    return statistics.fmean(diffs), means[int(0.025 * RESAMPLES)], means[int(0.975 * RESAMPLES) - 1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verilog", type=Path, required=True)
    ap.add_argument("--ref", type=Path, nargs="+", required=True)
    ap.add_argument("--model", nargs="+", action="append", required=True, metavar="NAME FILE")
    a = ap.parse_args()
    a.ref = [f.resolve() for f in a.ref]
    a.model = [[name, *[str(Path(f).resolve()) for f in files]] for name, *files in a.model]
    os.chdir(a.verilog)  # score.score resolves each record's task_dir from the Verilog folder
    sys.path.insert(0, str(a.verilog.resolve()))
    import score  # noqa: E402  (the scorer lives in the Verilog checkout named on the command line)
    ref = per_task(a.ref, score)
    n = len(ref)
    print(f"reference: {len(a.ref)} samples per task, pass@1 {statistics.fmean(ref.values()):.4f} "
          f"({statistics.fmean(ref.values()) * n:.1f}/{n})")
    for name, *files in a.model:
        model = per_task([Path(f) for f in files], score)
        if set(model) != set(ref):
            raise SystemExit(f"{name}: not the same tasks as the reference")
        mean, lo, hi = interval(ref, model)
        verdict = "beats" if lo > 0 else ("worse than" if hi < 0 else "inside the noise of")
        print(f"{name}: {len(files)} samples per task, pass@1 {statistics.fmean(model.values()):.4f} "
              f"({statistics.fmean(model.values()) * n:.1f}/{n}); difference {mean:+.4f} "
              f"[{lo:+.4f}, {hi:+.4f}] 95%: {verdict} the reference")


if __name__ == "__main__":
    main()
