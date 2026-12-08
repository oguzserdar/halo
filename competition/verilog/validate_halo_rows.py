#!/usr/bin/env python3
"""Check offline-GRPO rows against Halo's data contract at a pinned commit, without installing Halo.

What runs, and what does not:
  * RUNS Halo's own ``render_prompt_completions`` (halo/data/pipeline/prompt_completion.py:13-32), read with
    ``git show <commit>:<path>`` from a local Halo checkout at run time and executed unmodified. Its three
    module-level imports need transformers and Halo's package, which are not installed here, so they are replaced by
    inert stubs; the function itself calls none of them. No Halo source is copied into this repository.
  * The chat template is a ChatML stand-in (<|im_start|>role\\n...<|im_end|>\\n). The real Nemotron 3.5 Lightning
    template (it adds <think></think> to assistant turns, per examples/sft/nemotron_h/nemotron-3.5-lightning-ep8-lora.yaml:80-82)
    was NOT run: it needs the tokenizer download. The prefix invariant it tests is the one the trainer enforces.
  * Re-implements, citing the source, the row checks Halo applies before training: completions/rewards length match
    (halo/trainers/grpo/offline/group_rows.py:36-44), finite rewards (halo/trainers/grpo/objective/advantages.py:76-84),
    string message content (images refused, scripts/training/grpo/offline.py:41-44), one row per group
    (agent-docs/training-methods/grpo/offline.md:14).
  * Computes the default quantile_norm advantages with the standard library, mirroring advantages.py:36-39 (average
    ranks for ties, (rank - 0.5)/n, inverse normal CDF, clip to [-10, 10] at :98), to show every group trains.
  * NOT run: Halo's native dataset loader (load_script_datasets), its YAML parser, tokenisation and the trainer.
"""

import argparse
import json
import math
import subprocess
import sys
import types
from pathlib import Path
from statistics import NormalDist

RENDERER_PATH = "halo/data/pipeline/prompt_completion.py"


def load_halo_renderer(checkout: Path, commit: str):
    src = subprocess.run(["git", "-C", str(checkout), "show", f"{commit}:{RENDERER_PATH}"],
                         capture_output=True, text=True, check=True).stdout
    stubs = {
        "transformers": {"PreTrainedTokenizerBase": object},
        "halo": {}, "halo.data": {}, "halo.models": {}, "halo.models.introspection": {},
        "halo.data.chat_render": {"lacks_emitted_bos": None},
        "halo.data.turn_markers": {"lacks_terminator": None},
        "halo.models.introspection.context_window": {"is_bounded_length": None},
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        for name, attrs in stubs.items():
            mod = types.ModuleType(name)
            mod.__dict__.update(attrs)
            sys.modules[name] = mod
        ns = {"__name__": "halo_prompt_completion_pinned"}
        exec(compile(src, f"{commit}:{RENDERER_PATH}", "exec"), ns)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return ns["render_prompt_completions"], src


def chatml(messages):
    return "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)


def quantile_norm(rewards):
    order = sorted(range(len(rewards)), key=lambda i: rewards[i])
    ranks = [0.0] * len(rewards)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and rewards[order[j + 1]] == rewards[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1  # average rank, 1-based, as scipy.stats.rankdata
        i = j + 1
    n = len(rewards)
    return [max(-10.0, min(10.0, NormalDist().inv_cdf((r - 0.5) / n))) for r in ranks]


def check_messages(msgs, where):
    if not isinstance(msgs, list) or not msgs:
        raise ValueError(f"{where}: must be a non-empty list of messages")
    for m in msgs:
        if not isinstance(m, dict) or not isinstance(m.get("role"), str) or not isinstance(m.get("content"), str):
            raise ValueError(f"{where}: every message needs string role and string content")


def validate(path: Path, render):
    report, problems = [], []
    seen_prompts = set()
    for n, line in enumerate(path.read_text().splitlines(), 1):
        try:
            row = json.loads(line)
            for key in ("prompt", "completions", "rewards"):
                if key not in row:
                    raise ValueError(f"missing {key}")
            check_messages(row["prompt"], "prompt")
            if not isinstance(row["completions"], list) or len(row["completions"]) < 2:
                raise ValueError("completions must list at least 2 completions")
            for i, c in enumerate(row["completions"]):
                check_messages(c, f"completions[{i}]")
                if any(m["role"] != "assistant" for m in c):
                    raise ValueError(f"completions[{i}] holds a non-assistant turn")
            if len(row["completions"]) != len(row["rewards"]):
                raise ValueError("completions/rewards length mismatch")
            if not all(isinstance(r, (int, float)) and math.isfinite(r) for r in row["rewards"]):
                raise ValueError("non-finite or non-numeric reward")
            key = json.dumps(row["prompt"], sort_keys=True)
            if key in seen_prompts:
                raise ValueError("prompt repeats an earlier row: it would form a second, separate group")
            seen_prompts.add(key)
            prompt_text, comp_texts = render(chatml, row["prompt"],
                                             [("completions", c) for c in row["completions"]])
            if not prompt_text or any(not t for t in comp_texts):
                raise ValueError("empty rendered prompt or completion")
            adv = quantile_norm([float(r) for r in row["rewards"]])
            report.append((row.get("task_id", f"row{n}"), row["rewards"], adv))
        except Exception as e:  # noqa: BLE001 - every row problem is reported, then the run fails
            problems.append(f"row {n}: {e}")
    return report, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rows", type=Path)
    ap.add_argument("--halo-checkout", type=Path, required=True)
    ap.add_argument("--commit", default="80c3e90")
    a = ap.parse_args()
    render, src = load_halo_renderer(a.halo_checkout, a.commit)
    import hashlib
    print(f"Halo renderer {a.commit}:{RENDERER_PATH} sha256 {hashlib.sha256(src.encode()).hexdigest()}")
    report, problems = validate(a.rows, render)
    mixed = 0
    for task, rewards, adv in report:
        tied = len(set(rewards)) == 1
        mixed += not tied
        print(f"  {task:20s} rewards={[round(r, 3) for r in rewards]} quantile_norm={[round(x, 2) for x in adv]}"
              f"{'  (tied: zero gradient)' if tied else ''}")
    print(f"{len(report)} rows passed, {len(problems)} failed; {mixed} groups with mixed rewards")
    for p in problems:
        print("FAIL", p)
    sys.exit(1 if problems or not report else 0)


if __name__ == "__main__":
    main()
