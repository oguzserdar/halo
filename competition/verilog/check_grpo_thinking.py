#!/usr/bin/env python3
"""Check build_grpo_thinking.py rows the way Halo's offline GRPO tokenizes them: for every completion, render(prompt +
completion) minus render(prompt) with Lightning's chat template, tokenized as Halo does (alone; joint and alone agree on these rows),
must start with the served assistant header and then the model's sampled ids, up to max_completion_length tokens
(the part training sees). Every row's prompt must be the task's own prompt, every reward binary, and each completion
must be the manifest's record (its text and token count).

    python3 check_grpo_thinking.py --rows rows.jsonl --manifest manifest.json --template chat_template.jinja \
        --tokenizer tokenizer.json --run <sampler dir> [--run ...] --max-completion-length 12288
Exits non-zero on any mismatch.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from jinja2.sandbox import ImmutableSandboxedEnvironment
from tokenizers import Tokenizer

TEMPLATE_SHA256 = "58933db77d3099b4f78c55a38347a72e1ea05b97d6bd8f38775303dc0194e0a9"  # chat_template.jinja of the release at a9904d24, fetched from the Hub
HEADER = "<|im_start|>assistant\n<think>\n"


def renderer(template_path: Path):
    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True, extensions=["jinja2.ext.loopcontrols"])

    def fail(message):
        raise ValueError(message)
    env.globals["raise_exception"] = fail
    template = env.from_string(template_path.read_text())
    return lambda messages: template.render(messages=messages, add_generation_prompt=False, enable_thinking=True,
                                            bos_token="")


def records(runs):
    out = {}
    for run in runs:  # a Nebius sampler folder, or one annotated vLLM sample_completions file
        for name in ((run,) if run.is_file() else (run / "accepted.jsonl", run / "lightning.jsonl")):
            with open(name) as f:
                for line in f:
                    c = json.loads(line)
                    out.setdefault(c["completion_id"], c)
                    if run.is_file():  # one n=1 run per try (build_grpo_indist.py): ids carry the run seed
                        seed = json.loads(Path(str(run) + ".settings.json").read_text())["seed"]
                        out.setdefault(f"{c['completion_id']}@seed{seed}", c)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--template", type=Path, required=True)
    ap.add_argument("--tokenizer", type=Path, required=True)
    ap.add_argument("--run", type=Path, action="append", required=True)
    ap.add_argument("--max-completion-length", type=int, required=True)
    ap.add_argument("--tasks-root", type=Path, default=Path(__file__).resolve().parent)
    a = ap.parse_args()
    sys.path.insert(0, str(a.tasks_root))
    from prompts import task_messages  # noqa: PLC0415 - the checkout given, not this file's
    from tasksets import load_taskset  # noqa: PLC0415
    if hashlib.sha256(a.template.read_bytes()).hexdigest() != TEMPLATE_SHA256:
        sys.exit(f"{a.template} is not the release's chat template (sha256 {TEMPLATE_SHA256})")
    render = renderer(a.template)
    tok = Tokenizer.from_str(a.tokenizer.read_text())
    manifest = json.loads(a.manifest.read_text())
    rows = [json.loads(line) for line in a.rows.read_text().splitlines()]
    if hashlib.sha256(a.rows.read_bytes()).hexdigest() != manifest["summary"]["rows_sha256"]:
        sys.exit("rows sha256 is not the manifest's")
    tasksets = {}  # one task set for the whole file, or one per row (build_grpo_indist.py)

    def taskset_of(line):
        name = line.get("taskset") or manifest["summary"]["taskset"]
        return tasksets.setdefault(name, load_taskset(name))
    recs = records(a.run)
    header = tok.encode(HEADER, add_special_tokens=False).ids
    bad, checked = [], 0
    for row, line in zip(rows, manifest["rows"], strict=True):
        if row["prompt"] != task_messages(taskset_of(line).get(line["task_id"])):
            bad.append((line["row"], "prompt is not the task's"))
            continue
        binary = line.get("binary", row["rewards"])
        if any(r not in (0.0, 1.0) for r in binary) or row["rewards"] != line["rewards"]:
            bad.append((line["row"], "verdicts not binary or rewards not the manifest's"))
        elif "binary" in line:  # round 3 length term, recomputed here on its own
            lo, hi = min(line["tokens"]), max(line["tokens"])
            want = []
            for t, b, d in zip(line["tokens"], binary, line["decl"], strict=True):
                lam = 0.5 - (t - lo) / (hi - lo) if hi > lo else 0.0
                want.append(round(1.0 + lam, 4) if b == 1.0 else (-0.5 if d else round(min(0.0, lam), 4)))
            if want != row["rewards"]:
                bad.append((line["row"], "shaped rewards do not follow the length term"))
        prompt_text = render(row["prompt"])
        prompt_ids = tok.encode(prompt_text, add_special_tokens=False).ids
        checks = line.get("token_checks") or ["ids"] * len(line["completion_ids"])
        for comp, cid, reward, how in zip(row["completions"], line["completion_ids"], binary, checks, strict=True):
            c = recs.get(cid.split("#")[0])
            text = comp[0]["content"][len("<think>\n"):] if comp[0]["content"].startswith("<think>\n") else None
            if how == "truncated":  # budget-truncated pass: a prefix of the record's own thinking + its own answer
                if c is None or text is None or "</think>" not in text or "</think>" not in c["emitted_text"]:
                    bad.append((cid, "truncated pass without its record"))
                    continue
                t_think, t_tail = text.split("</think>", 1)
                r_think, r_tail = c["emitted_text"].split("</think>", 1)
                if t_tail != r_tail or not r_think.startswith(t_think.rstrip("\n")) or len(t_think) >= len(r_think):
                    bad.append((cid, "truncated pass is not a prefix of its record's thinking plus its answer"))
                    continue
            elif c is None or comp[0]["content"] != "<think>\n" + c["emitted_text"]:
                bad.append((cid, "completion is not its record's emitted text"))
                continue
            full = render(row["prompt"] + comp)
            if not full.startswith(prompt_text):
                bad.append((cid, "template broke the prompt prefix"))
                continue
            full_ids = tok.encode(full, add_special_tokens=False).ids
            if full_ids[:len(prompt_ids)] != prompt_ids:
                bad.append((cid, "a token merges across the prompt boundary"))
                continue
            whole = full_ids[len(prompt_ids):]
            if reward == 1.0 and len(whole) > a.max_completion_length:
                bad.append((cid, f"a pass of {len(whole)} tokens would be cut at {a.max_completion_length} and rewarded"))
                continue
            got = whole[:a.max_completion_length]
            sampled = list(c["completion_token_ids"])
            if how == "truncated":
                sampled = tok.encode(text, add_special_tokens=False).ids + sampled[len(sampled) - 1:]
            elif how == "text":  # a non-canonical turn: Halo trains its text's canonical encoding (+ <|im_end|> if closed)
                sampled = tok.encode(c["emitted_text"], add_special_tokens=False).ids + sampled[len(sampled) - 1:] \
                    if c.get("finish_reason") == "stop" else tok.encode(c["emitted_text"], add_special_tokens=False).ids
            want = (header + sampled)[:a.max_completion_length]
            if got[:len(want)] != want:
                bad.append((cid, "rendered tokens differ from header + sampled ids within the cap"))
                continue
            checked += 1
    print(json.dumps({"completions_checked": checked, "failures": len(bad), "first": bad[:5]}))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
