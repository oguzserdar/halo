#!/usr/bin/env python3
"""Build Halo offline-GRPO rows from sampled completions, scored by score.py.

Input (--completions, JSONL, one line per completion), as eval/sample_completions.py writes it, with its sidecar
<completions>.settings.json (run seed, model, n, task set digest, thinking off):
    {"task": "<task id>", "task_dir": "<task directory>", "spec_sha256": "<sha256 of the spec.md sampled from>",
     "completion_id": "...", "source": "model:<name>" | "fixture:<name>", "sample_index": i, "request_seed": s,
     "message": {"role": "assistant", "content": "...", ...extras},
     "finish_reason": "stop" | "length" | ...}

Output (--out, JSONL, one line per task = one advantage group), the contract of Halo at 2e91de0e
(agent-docs/training-methods/grpo/offline.md:12-24, scripts/training/grpo/offline.py:41-53):
    {"prompt": [messages], "completions": [[assistant message], ...], "rewards": [float, ...], "task_id": "..."}
The assistant message is stored as sampled, the way Halo's own rejection sampler stores a turn
(halo/entrypoints/reward_scoring.py:123-138 and halo/entrypoints/rejection_sampling.py:124-144).

Every guard on the input (train-role sets and items only, known sources, one record per slot, the run's settings,
references, truncation) is in train_intake.py, shared with build_sft_rows.py. This file chooses the groups:
  * a group needs at least 2 scored completions;
  * by default a group must hold at least one full pass (reward 1.0): with rank advantages a group whose best answer
    only compiles, or passes some checks, pushes toward one wrong design as hard as pass against fail, and one offline
    round cannot correct it. --partial-credit keeps those groups too (the ablation);
  * a group whose rewards are all equal is dropped unless --keep-tied: it carries no advantage (offline.md:26) and,
    under drop_degenerate_groups, a split left with only tied groups makes Halo raise (group_rows.py:110-127);
  * --max-family-share caps each family's share of the rows written.
The manifest records every verdict, every requested slot (missing ones included), the run seed, model and model
revision, and a sizing line: optimizer steps per pass from the completion rows written, for 2 and 3 passes with
6-8 saves, as CLI overrides for the LoRA config.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import train_intake  # noqa: E402
from prompts import task_messages  # noqa: E402
from train_intake import CUT_FINISH_REASONS, normalise, reference_hashes  # noqa: E402,F401

ROWS_PER_STEP = 64  # the LoRA config: per_device_train_batch_size 1 x gradient_accumulation_steps 32 x 2 ranks


def has_pass(rewards) -> bool:
    return any(r == 1.0 for r in rewards)


def build(completions_path: Path, allow_fixture: bool, keep_tied: bool = False, tasks: str = "hand-train",
          require_pass: bool = True, model_revision: str | None = None, max_family_share: float | None = None,
          settings_path: Path | None = None):
    intake = train_intake.load(completions_path, allow_fixture, tasks, model_revision, settings_path)
    groups, skipped = [], []
    per_task = train_intake.by_task(intake)
    # completion ids of each group, in row order, for the manifest (check_render_tokens.py maps rows back to records)
    intake.group_completion_ids = {t: [x["completion_id"] for x in items] for t, items in per_task.items()}
    for task_id in sorted(per_task):
        items = per_task[task_id]
        if len(items) < 2:
            skipped.append(task_id)
            continue
        groups.append({"prompt": task_messages(intake.taskset.get(task_id)),
                       "completions": [[x["message"]] for x in items],
                       "rewards": [x["reward"] for x in items], "task_id": task_id})
    rows = groups if keep_tied else [g for g in groups if len(set(g["rewards"])) > 1]
    if require_pass:
        rows = [g for g in rows if has_pass(g["rewards"])]
    rows, capped = train_intake.cap_family_share(
        rows, lambda g: intake.family(g["task_id"]), lambda g: hashlib.sha256(g["task_id"].encode()).hexdigest(),
        max_family_share)
    intake.run["family_cap"] = {"max_family_share": max_family_share, "groups_dropped": capped}
    return rows, intake.manifest, skipped, groups, intake


def summarise(rows, manifest, skipped, groups, intake, require_pass=True):
    """Counts over every requested slot, every built group (before filtering) and the rows written."""
    per_task = train_intake.by_task(intake)
    mixed = sum(1 for g in groups if len(set(g["rewards"])) > 1)
    # functional_mixed (kept for PAID_STEP.md): rewards differ AND some completion earned more than compile credit.
    functional = sum(1 for g in groups if len(set(g["rewards"])) > 1 and max(g["rewards"]) > 0.05)
    # distinct_accuracies: at least two designs that RAN differ in checks passed. A compile failure beside one pass
    # is not counted: no two simulated designs differ there.
    distinct = sum(1 for g in groups if train_intake.distinct_accuracies(per_task[g["task_id"]]) >= 2)
    completion_rows = sum(len(r["rewards"]) for r in rows)
    families = {}
    for r in rows:
        fam = intake.family(r["task_id"])
        families[fam] = families.get(fam, 0) + 1
    return {**train_intake.base_summary(intake),
            "require_pass": require_pass,
            "groups": len(groups), "groups_mixed_rewards": mixed, "groups_functional_mixed": functional,
            "groups_distinct_accuracies": distinct, "groups_with_full_pass": sum(has_pass(g["rewards"]) for g in groups),
            "groups_mixed_with_full_pass": sum(1 for g in groups if len(set(g["rewards"])) > 1 and has_pass(g["rewards"])),
            "groups_all_tied": len(groups) - mixed,
            "completions_in_groups": sum(len(g["rewards"]) for g in groups),
            "completions_full_pass": sum(1 for x in intake.scored if x["reward"] == 1.0),
            "prompts_with_full_pass": len({x["task"] for x in intake.scored if x["reward"] == 1.0}),
            "rows_written": len(rows), "completions_in_rows": completion_rows, "rows_per_family": dict(sorted(families.items())),
            "completions_matching_a_reference": sum(1 for m in manifest if m.get("matches_reference")),
            "verdicts": train_intake.slot_counts(intake)["verdicts"], "tasks_skipped_under_2": skipped,
            "sizing": train_intake.sizing(completion_rows, ROWS_PER_STEP)}


def headline(summary) -> str:
    sl, sz = summary["slots"], summary["sizing"]
    n = sl["completions_per_prompt"] or "?"
    return (f"prompts {sl['prompts']} x completions {n} = {sl['requested_slots']} slots requested; "
            f"received {sl['received']}, missing {sl['missing']}, truncated {sl['truncated']}, "
            f"unscored {sl['unscored']}, scored {sl['scored']}; groups {summary['groups']}, "
            f"with a distinct accuracy {summary['groups_distinct_accuracies']}, with a full pass "
            f"{summary['groups_with_full_pass']}; rows written {summary['rows_written']} "
            f"({summary['completions_in_rows']} completion rows) -> {sz['steps_per_pass']} steps a pass at "
            f"{sz['rows_per_step']}; 2 passes: {sz['2_passes']['cli']}; 3 passes: {sz['3_passes']['cli']}")


def main():
    ap = argparse.ArgumentParser(description="Score completions and write Halo offline-GRPO rows.")
    ap.add_argument("--completions", required=True, type=Path)
    ap.add_argument("--settings", type=Path, help="the sampler's settings file (default <completions>.settings.json)")
    ap.add_argument("--tasks", default="hand-train",
                    help="hand-train (default) or a generate.py folder of split train")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--model-revision", help="hub revision (commit) of the sampled model; required for model sources")
    ap.add_argument("--allow-fixture", action="store_true", help="accept fixture:* completions (smoke data only)")
    ap.add_argument("--keep-tied", action="store_true", help="also write groups whose rewards are all equal")
    ap.add_argument("--partial-credit", action="store_true",
                    help="ablation: also write groups with no full pass (default: only groups holding a 1.0)")
    ap.add_argument("--max-family-share", type=float, help="cap each family's share of the rows written, e.g. 0.2")
    a = ap.parse_args()
    train_intake.verify_outputs_apart([a.out, a.manifest], [a.completions, a.settings])
    require_pass = not a.partial_credit
    rows, manifest, skipped, groups, intake = build(a.completions, a.allow_fixture, a.keep_tied, a.tasks,
                                                    require_pass, a.model_revision, a.max_family_share, a.settings)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = summarise(rows, manifest, skipped, groups, intake, require_pass)
    row_ids = [{"row": i, "task_id": r["task_id"], "completion_ids": intake.group_completion_ids[r["task_id"]]}
               for i, r in enumerate(rows)]
    a.manifest.write_text(json.dumps({"summary": summary, "rows": row_ids, "completions": manifest}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(headline(summary))
    if not rows:
        sys.exit("no group to write: every group tied, held no full pass, or held fewer than two scored completions")


if __name__ == "__main__":
    main()
