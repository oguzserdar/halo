"""Write the modal_sample plan that samples one model on dev and val for the base-vs-SFT comparison, with the same
settings for both models so eval_pass1 compares them.

    python3 make_eval_plan.py --model base --sets dev,val --seeds 1234 --out eval-base-devval.json
    python3 make_eval_plan.py --model sft --sft-run <modal_G stamp> --sft-step <max_steps> --sets dev,val \
        --seeds 1234 --out eval-sft-devval.json

--sets dev,val or dev (the dev-only fallback when the budget covers no more).

Each set is sampled at each given decoding seed (eval/PLAN.md's run seeds are 1234, 2234 and 3234), n answers per
item, thinking off (the sampler's default) or on, max_tokens 32768 (owner, 5 Dec: ScaleRTL's length), 16384 or 8192, each step capped at exactly its items x n requests. The
base is the pinned release; the SFT model is the merged save modal_G left at runs/<stamp>/sft/checkpoint-<step> on
its volume, served under the name lightning-sft and recorded with that folder as its revision. Answers are scored locally afterwards with eval/eval_pass1.py, which logs every run to
eval/RUNS.jsonl. Past 16384 the plan records max_model_len, vLLM's context: the longest prompt of its sets (every UTF-8
byte a token, plus sample_job.PROMPT_TEMPLATE_TOKENS per message and for the generation prompt) plus max_tokens, and
the owner's early stop LENGTH_STOP: more than 25% of the first 40 answers cut at max_tokens stops the run, through each
step's --stop-file ({out}/<step>.stop; the sampler needs that option). Those
plans also sample at NVIDIA_SAMPLING (temperature 1.0, top_p 0.95); plans up to 16384 keep the sampler's defaults.
"""

import argparse
import json
from pathlib import Path

from bakeoff import VERILOG
from sample_job import BASE, LEGACY_MAX_TOKENS, TRAINED_ROOT, Serve, prompt_tokens_bound

# eval-params (owner, 6 Dec): training families at held-out sizes, a diagnostic reported apart, never a headline.
# official (owner, 8 Dec): the held-out eval set (role "eval" in its manifest), sampled only with the frozen settings
# (eval/FROZEN_SETTINGS.json, checked by the sampler) and only for base and the one chosen model.
SETS = (("dev", "items/dev-0b63d4ba", 213), ("val", "items/val-seed4", 100),
        ("eval-params", "items/eval-params-seed6", 100), ("official", "items/eval-seed5", 200))
PLAN_SEEDS = (1234, 2234, 3234)  # eval/PLAN.md: the run seeds, the same for both models
N_CHOICES = (4, 1)  # answers per item at each seed: 4 as the measured step E run used, or 1 when the budget is short
LENGTH_STOP = {"after": 40, "share": 0.25}  # owner, 5 Dec, for the 32k evals
NVIDIA_SAMPLING = ["--temperature", "1.0", "--top-p", "0.95"]  # owner, 5 Dec: NVIDIA's setting, every 32k plan on
MAX_TOKENS_CHOICES = (32768, 16384, 8192)  # ScaleRTL's limit, the earlier frozen one, or half of that


def serve_for(model: str, sft_run: str | None, sft_step: int | None) -> Serve:
    if model == "base":
        return BASE
    if not sft_run or "/" in sft_run or not sft_step or sft_step < 1:
        raise SystemExit("--sft-run (the modal_G stamp) and --sft-step (its max_steps) name the merged save served")
    folder = f"{TRAINED_ROOT}runs/{sft_run}/sft/checkpoint-{sft_step}"
    return Serve(folder, folder, "lightning-sft")


def build_plan(model: str, seeds, sft_run: str | None = None, sft_step: int | None = None,
               sets=("dev", "val"), n: int = 4, max_tokens: int = 16384, thinking: str = "off") -> dict:
    if not seeds or len(set(seeds)) != len(seeds) or not set(seeds) <= set(PLAN_SEEDS):
        raise SystemExit(f"--seeds must be distinct run seeds of eval/PLAN.md {PLAN_SEEDS}")
    known = [name for name, _, _ in SETS]
    if not sets or len(set(sets)) != len(sets) or not set(sets) <= set(known):
        raise SystemExit(f"--sets must be distinct names among {known}")
    if max_tokens not in MAX_TOKENS_CHOICES:
        raise SystemExit(f"--max-tokens must be one of {MAX_TOKENS_CHOICES}")
    if thinking not in ("off", "on"):
        raise SystemExit("--thinking must be off or on")
    if n not in N_CHOICES:
        raise SystemExit(f"--n must be one of {N_CHOICES}")
    serve = serve_for(model, sft_run, sft_step)
    steps = [[f"{model}-{name}-s{seed}", "sample",
              ["--model-revision", serve.revision, "--tasks", path, "--n", str(n), "--seed", str(seed),
               *(["--thinking", "on"] if thinking == "on" else []),  # off is the sampler's default
               *(NVIDIA_SAMPLING if max_tokens > LEGACY_MAX_TOKENS else []),
               *(["--stop-file", f"{{out}}/{model}-{name}-s{seed}.stop"] if max_tokens > LEGACY_MAX_TOKENS else []),
               "--max-tokens", str(max_tokens), "--max-requests", str(count * n),
               "--out", f"{{out}}/{model}-{name}-s{seed}.jsonl"]]
             for name, path, count in SETS if name in sets for seed in seeds]
    plan = {"serve": {"model": serve.model, "revision": serve.revision, "served_name": serve.served_name},
            "steps": steps}
    if max_tokens > LEGACY_MAX_TOKENS:
        plan["max_model_len"] = max(prompt_tokens_bound(VERILOG, path) for name, path, _ in SETS
                                    if name in sets) + max_tokens
        plan["stop_if_length_share"] = dict(LENGTH_STOP)
    return plan


def build_epoch_plans(sft_run: str, sft_steps: list[int]) -> list[dict]:
    """One SFT dev eval per epoch checkpoint of ``sft_run``: the base 32k thinking-on dev eval (dev, n 1, seed 1234)
    but for the served checkpoint."""
    return [build_plan("sft", [1234], sft_run, step, ["dev"], 1, 32768, "on") for step in sft_steps]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", choices=("base", "sft"), required=True)
    ap.add_argument("--sft-run", help="the modal_G stamp of the SFT run (with --model sft)")
    ap.add_argument("--sft-step", type=int, help="the step of its merged save, the run's max_steps (with --model sft)")
    ap.add_argument("--sft-steps", type=lambda v: [int(x) for x in v.split(",")],
                    help="with --model sft: one plan per checkpoint step (the run's epoch saves), written as "
                         "<out stem>-step<N><suffix>")
    ap.add_argument("--seeds", required=True, type=lambda v: [int(x) for x in v.split(",")],
                    help="comma-separated run seeds, e.g. 1234")
    ap.add_argument("--sets", required=True, type=lambda v: v.split(","), help="dev,val or dev")
    ap.add_argument("--n", type=int, required=True, help="answers per item at each seed: 4 or 1")
    ap.add_argument("--max-tokens", type=int, default=16384, help="32768 (ScaleRTL), 16384 or 8192")
    ap.add_argument("--thinking", choices=("off", "on"), default="off")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    steps = a.sft_steps if a.sft_steps else [a.sft_step]
    if a.sft_steps and (a.model != "sft" or a.sft_step is not None or a.max_tokens != 32768 or a.thinking != "on"
                        or a.sets not in (["dev"], ["val"]) or a.n != 1):
        raise SystemExit("--sft-steps writes the epoch evals: --model sft (no --sft-step) with --sets dev or --sets "
                         "val, --n 1 --max-tokens 32768 --thinking on, as the base 32k thinking-on eval of that set")
    outputs = {a.out if not a.sft_steps else a.out.with_name(f"{a.out.stem}-step{step}{a.out.suffix}"):
               build_plan(a.model, a.seeds, a.sft_run, step, a.sets, a.n, a.max_tokens, a.thinking) for step in steps}
    if any(path.exists() for path in outputs):
        raise SystemExit(f"{[str(p) for p in outputs if p.exists()]} exist; plans are not overwritten")
    for path, plan in outputs.items():
        path.write_text(json.dumps(plan, indent=1) + "\n")
        print(path)


if __name__ == "__main__":
    main()
