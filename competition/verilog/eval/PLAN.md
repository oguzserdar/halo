# Base vs tuned pass@1 on the held-out tasks

## Measured protocol (the submitted result)

This is what ran for the submission, for the base model and the trained model alike:

| Setting | Value |
|---|---|
| Sets | official `items/eval-seed5` (200 items of the held-out families randfsm, seqdetect, debounce, gray, hamming, absdiff), the headline, scored on base and the chosen model only; dev `items/dev-0b63d4ba` (213 items, same families), used to choose; val `items/val-seed4` (100 items: bitfield, constdiv, oneshot) |
| Decoding | thinking on (`chat_template_kwargs` `{"enable_thinking": true}`), temperature 1.0, top_p 0.95, top_k -1, min_p 0, repetition_penalty 1, max_tokens 32768, prompt `v2` |
| Samples | n 1 per task per run seed |
| Run seeds | 1234, 2234 and 3234 on official and dev (pre-registered); 1234 on val. Each request seed is `eval/answers.request_seed(run seed, task id, sample index)` |
| Serving | vLLM 0.32.0 from Halo's `vllm-0.32.0` image, 2 x H100 on Modal, tensor parallel 2 (`competition/verilog/modal/modal_sample.py`) |
| Scoring | `eval/eval_pass1.py` per run; `results/rescore.py` recomputes every published number from `results/answers`, with the paired bootstrap 95% interval of the difference against the base, resampling tasks |

Each official seed is one command, `python3 -m eval.run_eval ... --tasks items/eval-seed5 --seed <seed> --n 1 --thinking on
--temperature 1.0 --top-p 0.95 --max-tokens 32768 --max-requests 200 --used-for official`, refused unless
`eval/FROZEN_SETTINGS.json` is frozen and committed (frozen from the base model's dev seed 1234 run, before the official
set was first scored). The sections below are the earlier plan, written for an offline GRPO model at other settings
(16 answers per task); they did not run and are kept as the record of that plan.

## Earlier plan (not run)

## What is compared

`nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` (base) against the export of the offline GRPO run (tuned), on the
official set `items/eval-seed5` (200 generated items of held-out families; the seven hand-written held-out tasks in
`splits.json` are a separate, smaller check). No held-out circuit family appears in training (`tests/test_repo.py` enforces it,
and `build_offline_grpo.py` refuses held-out task ids).

## Held fixed between the two runs

`eval/eval_pass1.py` refuses to compare runs whose `.settings.json` differ in any of these:

| Setting | Value |
|---|---|
| Prompt | `prompts.task_messages` (version `v1`), one user turn: spec + fixed instructions |
| Tasks | the 200 items of `items/eval-seed5` |
| Samples per task | n = 16 (N = 3,200 per model and seed; each command capped by `--max-requests 3200`) |
| Decoding | temperature 0.8, top_p 0.95, top_k -1, min_p 0, repetition_penalty 1, max_tokens 16384 (all stated in every request) |
| Seeds | each request's seed is `eval/answers.request_seed(run seed, task id, sample index)` (sha256-derived), with the same three run seeds for both models |
| Reasoning switch | `--thinking off` (default), sent as `chat_template_kwargs` `{"enable_thinking": false}` and recorded as `thinking` |
| Token ids | `return_token_ids` on by default: each record keeps `prompt_token_ids` and `completion_token_ids` (the choice's `token_ids`, unchanged) from vLLM, for the token-render check before training; a response without them is a failed request |
| Frozen settings | an official run (task set role `eval` from its manifest header, whatever the folder name, or `--used-for official`) is refused unless `eval/FROZEN_SETTINGS.json` is committed, unchanged, marked `"frozen": true` and matches it on the settings chosen on dev (prompt version, n, max_tokens, thinking, temperature, top_p, top_k, min_p, repetition_penalty; `eval/frozen.py`). Seeds and the model revision are not restricted (judges use their own); both go to `eval/RUNS.jsonl`. The committed file is a template marked not frozen, so every official run is refused until the lead freezes it; settings are chosen on dev only (`eval.frozen --from` accepts only a role `dev` run) |
| Extraction and scoring | `score.py`; the repo commit and the `iverilog` version are written to each run's `.settings.json` at sampling and printed again when `eval_pass1.py` scores |

## Serving

Before renting anything, run `python3 -m eval.paid_requests`: it exits non-zero unless `data/isolation-report.json`
passes for every registered set. `run_eval` takes no `--check-only`; it runs the whole gate (that report, the frozen
settings, the request count) itself before it sends a request or starts a server, and `eval.sample_completions`
takes `--check-only` to run the same gate and stop. Prefer `run_eval` without `--base-url`, which
starts vLLM itself only after that gate (`serve` checks isolation again before it launches). If the servers are
started by hand instead, start them only after the check passes:

vLLM 0.32.0 from Halo's image, one TP-2 server per model (see HALO_NOTES.md, "Serving"):

```bash
vllm serve nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16 --served-model-name lightning-base \
  --tensor-parallel-size 2 --mamba-ssm-cache-dtype float32 --reasoning-parser nemotron_v3 --port 8000
vllm serve "$CHECKPOINT" --served-model-name lightning-tuned \
  --tensor-parallel-size 2 --mamba-ssm-cache-dtype float32 --reasoning-parser nemotron_v3 --port 8001
```

Set `CHECKPOINT` to the newest checkpoint the run left (`save_steps: 4`, `save_total_limit: 1`; normally
`checkpoint-16`), a full fine-tune export (`save_only_model: true`; Halo `nemotron-h.md:38,44`: the export carries
the release's own config and loads in vLLM). For the LoRA config, `merge_expert_lora_on_save: true` makes
the save servable.

## Commands

```bash
# items/eval-seed5 holds 200 items; at n 16 that is 3,200 requests per run, the most --max-requests allows.
for seed in 1234 2234 3234; do
  python3 -m eval.run_eval --base-url http://localhost:8000 --model lightning-base --model-revision "$BASE_REV" \
    --tasks items/eval-seed5 --seed "$seed" --max-requests 3200 --out "data/eval/base-$seed.jsonl" \
    --used-for official || exit 1
  python3 -m eval.run_eval --base-url http://localhost:8001 --model lightning-tuned --model-revision "$CHECKPOINT" \
    --tasks items/eval-seed5 --seed "$seed" --max-requests 3200 --out "data/eval/tuned-$seed.jsonl" \
    --used-for official || exit 1
done
```

## Reported numbers

Counts with their denominators, per task and in total, for each model:

- pass@1 = samples with every check passing / N, with N = 3,200 per seed for both models;
- compile rate = samples that compiled and simulated / N;
- truncated, missing and unscored samples count as neither passed nor compiled, and each is listed. A simulator
  failure the design caused is scored (`sim_fail`, 0.0), so unscored means a real infrastructure problem, and any
  unscored or missing sample makes the command exit non-zero: rerun it, it is not a result.
- truncation rate: answers cut at max_tokens / returned answers, per family and overall, flagged at 1% or more
  (owner target under 1%; at 4096 the base was cut on 10% overall and 46% of hamming). Truncated answers score 0.
- wrong_ports: designs that compiled but whose ports differ from the spec (scored compile_fail).

Every run appends one line to `eval/RUNS.jsonl` (`eval/runlog.py`). No decision is made from official numbers.

With 200 items and 16 samples a difference of a few samples is noise. Report the counts, not a percentage alone, and
call a change real only when it is large against that sample size. The pipeline was dry-run against a stub server
(`tests/test_eval_pipeline.py`), which proves the request format and the counting, not any model.

## General-ability check: regenerating the selection (not done here)

`eval/general_selection.json` as committed is the earlier 1,000-item draw (sizes 200/300/300/100/100) with no
`selection_digest`, so `general_check gate` refuses every run until it is regenerated at the current sizes
(541/1500/1319/400+200, 3,960 prompts per run). Regenerating needs the network (the pinned Hugging Face revisions in
`eval/general_prepare.py`) and pyarrow, neither available on the machine this was prepared on. On a machine with both,
from `competition/verilog/`:

```bash
python3 -m eval.general_prepare --out data/general --selection eval/general_selection.json
git add eval/general_selection.json
```

Then commit the new `eval/general_selection.json`; the gate then accepts only items whose digest equals it.
