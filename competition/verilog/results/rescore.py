"""Re-score the published answers (results/answers) with score.py and print every number the submission states.

    cd competition/verilog && python3 results/rescore.py [--out /tmp/rescore.json]

CPU only, files scored in parallel: 2.6 minutes on a laptop. A pass is an answer not cut at max_tokens, with content, that score.py gives reward 1.0;
a task with no answer in a file counts as a fail. A file is named <model>-<set>-s<seed>[-<tag>]; a tag marks a run
at other settings (thinking off, 8k or 16k tokens, temperature 0.8) or a probe of training questions (hard157). "With the declaration fix" re-scores each compile failure whose
only errors are a redeclared output or an output assigned procedurally as a net, after train_intake.repaired_answer
(decl_repair) fixes the declaration; it is a measurement applied alike to both models, never part of the eval.
Intervals: 10,000 bootstrap resamples of tasks (seed 0) of the per-task mean difference over seeds."""

import argparse
import collections
import os
from concurrent.futures import ProcessPoolExecutor
import json
import random
import statistics
import sys
from pathlib import Path

VERILOG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VERILOG))

import score  # noqa: E402
import train_intake  # noqa: E402

ANSWERS = VERILOG / "results" / "answers"
SETS = {"dev": "items/dev-0b63d4ba", "official": "items/eval-seed5", "val": "items/val-seed4", "train": "items/train-seed1"}
SEEDS = {"dev": (1234, 2234, 3234), "official": (1234, 2234, 3234), "val": (1234,)}
LENGTH_BUCKETS = ((0, "<2k"), (2048, "2-4k"), (4096, "4-8k"), (8192, "8-16k"), (16384, "16k-32767"), (32768, "32768"))


def families(split: str) -> dict:
    out = {}
    for line in (VERILOG / SETS[split] / "manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row.get("family"):
            out[row["id"]] = row["family"]
    return out


def judge(answer: dict) -> dict:
    content = answer.get("content") or ""
    cut = answer.get("finish_reason") == "length"
    out = {"cut": cut, "tokens": answer.get("completion_tokens"), "pass": False, "fixed_pass": False,
           "compile_fail": False}
    if cut or not content:
        return out
    verdict = score.score(answer["task_dir"], content)
    out["pass"] = out["fixed_pass"] = verdict.get("reward") == 1.0
    out["compile_fail"] = verdict.get("status") == "compile_fail"
    if verdict.get("status") == "compile_fail":
        full = score.score(answer["task_dir"], content, full_log=True)
        fixed, _, _ = train_intake.repaired_answer(content, full["module"], full.get("compile_log") or full.get("reason") or "")
        if fixed is not None:
            out["fixed_pass"] = score.score(answer["task_dir"], fixed).get("reward") == 1.0
    return out


def load(name: str, split: str, fam: dict) -> dict:
    out = {}
    for line in (ANSWERS / f"{name}.jsonl").read_text().splitlines():
        answer = json.loads(line)
        if answer["task"] not in fam:
            raise SystemExit(f"{name}: task {answer['task']} is not in {SETS[split]}")
        out[answer["task"]] = judge(answer)
    if split == "train":  # a probe of chosen training questions: only the tasks it asked
        return out
    missing = {"cut": False, "tokens": None, "pass": False, "fixed_pass": False, "compile_fail": False, "missing": True}
    return {task: out.get(task, missing) for task in fam}


def bootstrap(diffs: list) -> dict:
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(10000))
    return {"mean_diff_per_task": round(statistics.fmean(diffs), 4), "ci95": [round(means[250], 4), round(means[9749], 4)],
            "share_resamples_le_0": round(sum(m <= 0 for m in means) / len(means), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, help="also write the JSON here (outside the repository)")
    args = ap.parse_args()
    fam = {split: families(split) for split in SETS}
    res, report = {}, {"runs": {}}
    names = [path.stem for path in sorted(ANSWERS.glob("*.jsonl"))]
    splits = [name.split("-")[1] for name in names]
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:  # one answer file per task
        loaded = list(pool.map(load, names, splits, [fam[sp] for sp in splits]))
    for name, r in zip(names, loaded):
        res[name] = r
        report["runs"][name] = {"tasks": len(r), "answers": sum(not v.get("missing") for v in r.values()),
                                "pass": sum(v["pass"] for v in r.values()),
                                "pass_with_declaration_fix": sum(v["fixed_pass"] for v in r.values()),
                                "cut_at_max_tokens": sum(v["cut"] for v in r.values()),
                                "compile_fail": sum(v["compile_fail"] for v in r.values()),
                                "compiles_but_fails": sum(not v["pass"] and not v["cut"] and not v["compile_fail"]
                                                          and not v.get("missing") and v["tokens"] is not None
                                                          for v in r.values()),
                                "median_completion_tokens": statistics.median(
                                    v["tokens"] for v in r.values() if v["tokens"] is not None)}

    def runs(model, split):
        return [res[f"{model}-{split}-s{s}"] for s in SEEDS[split]]

    for key, label in (("pass", "as scored"), ("fixed_pass", "with the declaration fix on both models")):
        block = {}
        for name, splits in (("dev", ["dev"]), ("official", ["official"]), ("val", ["val"]),
                             ("dev+official", ["dev", "official"])):
            diffs = [statistics.fmean(m[t][key] - b[t][key] for m, b in zip(runs("v3full158", sp), runs("base", sp)))
                     for sp in splits for t in fam[sp]]
            block[name] = {"tasks": len(diffs), **bootstrap(diffs)}
            if len(splits) == 1:
                for model in ("base", "v3full158"):
                    block[name][f"{model}_mean_pass"] = round(statistics.fmean(
                        sum(v[key] for v in r.values()) for r in runs(model, splits[0])), 2)
        report[f"v3full158_vs_base_{key}"] = {"label": label, **block}
    # GRPO round 1 (offline GRPO on v3full checkpoint 158, checkpoint 176): official 3 seeds and dev seed 1234
    grpo = {}
    for ref in ("base", "v3full158"):
        diffs = [statistics.fmean(m[t]["pass"] - b[t]["pass"] for m, b in zip(runs("grpo176", "official"),
                                                                             runs(ref, "official")))
                 for t in fam["official"]]
        grpo[f"official_vs_{ref}"] = {"tasks": len(diffs), **bootstrap(diffs)}
    grpo["official_per_seed"] = [sum(v["pass"] for v in r.values()) for r in runs("grpo176", "official")]
    grpo["official_mean_pass"] = round(statistics.fmean(grpo["official_per_seed"]), 2)
    grpo["official_cut_at_max_tokens"] = [sum(v["cut"] for v in r.values()) for r in runs("grpo176", "official")]
    grpo["dev_s1234_pass"] = sum(v["pass"] for v in res["grpo176-dev-s1234"].values())
    # Same mechanical declaration repair on every model (measurement only, not the eval)
    for ref in ("base", "v3full158"):
        diffs = [statistics.fmean(m[t]["fixed_pass"] - b[t]["fixed_pass"] for m, b in zip(runs("grpo176", "official"),
                                                                                         runs(ref, "official")))
                 for t in fam["official"]]
        grpo[f"repaired_official_vs_{ref}"] = {"tasks": len(diffs), **bootstrap(diffs)}
    grpo["repaired_official_mean_pass"] = {m: round(statistics.fmean(sum(v["fixed_pass"] for v in r.values())
                                                                    for r in runs(m, "official")), 2)
                                           for m in ("base", "v3full158", "grpo176")}
    grpo["official_per_family_3_seeds"] = {
        f: {"answers": 3 * sum(x == f for x in fam["official"].values()),
            **{m: sum(r[t]["pass"] for r in runs(m, "official") for t, x in fam["official"].items() if x == f)
               for m in ("base", "v3full158", "grpo176")}}
        for f in sorted(set(fam["official"].values()))}
    report["grpo176"] = grpo
    # Trials after round 1, not submitted (dev seed 1234 only): GRPO round 2 checkpoint 60, in-distribution checkpoint 312, part B
    report["trials_dev_s1234"] = {m: {"pass": sum(v["pass"] for v in res[f"{m}-dev-s1234"].values()),
                                      "cut_at_max_tokens": sum(v["cut"] for v in res[f"{m}-dev-s1234"].values())}
                                  for m in ("grpor2step60", "indist312", "partb")}
    per_family = {}
    for split in ("dev", "official"):
        for f in sorted(set(fam[split].values())):
            tasks = [t for t, x in fam[split].items() if x == f]
            row = {"tasks": len(tasks), "seeds": len(SEEDS[split])}
            for model in ("base", "v3full158"):
                for key, suffix in (("pass", ""), ("fixed_pass", "_with_fix"), ("cut", "_cut")):
                    row[model + suffix] = sum(r[t][key] for r in runs(model, split) for t in tasks)
            per_family[f"{split}/{f}"] = row
    report["per_family_summed_over_seeds"] = per_family
    report["any_and_all_seeds"] = {
        f"{model}/{split}": {"any": sum(any(r[t]["pass"] for r in runs(model, split)) for t in fam[split]),
                             "all": sum(all(r[t]["pass"] for r in runs(model, split)) for t in fam[split]),
                             "tasks": len(fam[split])}
        for split in ("dev", "official") for model in ("base", "v3full158")}
    hist = {}
    for split in ("dev", "official"):
        for model in ("base", "v3full158"):
            toks = [v["tokens"] for r in runs(model, split) for v in r.values() if v["tokens"] is not None]
            counts = collections.Counter(next(lab for lo, lab in reversed(LENGTH_BUCKETS) if t >= lo) for t in toks)
            hist[f"{model}/{split}"] = {"answers": len(toks), "median": statistics.median(toks),
                                        **{lab: counts[lab] for _, lab in LENGTH_BUCKETS}}
    report["completion_tokens_histogram"] = hist
    text = json.dumps(report, indent=1)
    print(text)
    if args.out:
        args.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
