# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-nemotron
- Model: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16 (revision a9904d24bcc1d289a1950fa9d2b978c47cf903b9)
- Best-use tracks: modal, nebius, white-circle
- Team lead: @oguzserdar
- Branch of the public fork that holds the final code: ft-nemotron-verilog

## Update: offline GRPO round 1 (the submitted model)

- Model: oguzserdar/nemotron-lightning-verilog-grpo (revision 5d918b7c666320912a4df746b770eaecf49bbe8a).
- Start: the SFT model below (oguzserdar/nemotron-lightning-verilog-sft).
- Training: one round of offline GRPO with Halo, LoRA r16 on one H200 (HF Jobs), 176 steps.
- Data: 387 groups, 1,402 completions (580 passes, 122 cut-offs kept as negatives).
  - The completions are base Lightning's own answers on training questions, sampled at the eval settings with no
    system prompt.
  - Reward is binary: 1.0 for a full simulator pass, 0.0 for anything else.
- Official, seeds 1234, 2234, 3234: 104, 96, 98, mean 99.3. Base: 86.0. SFT model: 91.3.
- Paired bootstrap: vs base +0.067 [+0.017, +0.117]; vs the SFT model +0.040 [-0.002, +0.082].
- Dev seed 1234: 121. SFT model: 110.
- Negative:
  - More answers are cut at 32768 tokens. Official: 41, 37, 44 per seed, against 82 of 599 for the SFT model.
  - The gain is correctness, not shorter thinking.
- Evals ran on Modal with the same launcher, image, code export and plans as every other number; only the model path
  changed.

## What changed and why

The task is writing a Verilog module from a spec; the Icarus Verilog simulator decides each answer. Training uses 14
circuit families; dev and official scores come from 6 other families, val from 3 more, so the gain measured is
transfer. The base model answered 600 generated training questions 4 times each with thinking on; the 1,491 answers
that pass every check were trained whole, reasoning included (base-model output only). LoRA rank 64 on the attention,
Mamba and expert projections, one epoch, packing, expert parallel 2 on 2x H200: 158 steps, run 20261205-193526-7ee1f3,
checkpoint 158. Recipe: `configs/sft-lightning-verilog-lora-v3full.yaml`. Mixes with Kimi-K3.1-Pro traces scored
below base on dev; mixes with gpt-oss-120b answers scored within seed noise of the own-traces runs (manifest notes).

## Result

Official set (200 tasks; base and the chosen model only), seeds 1234, 2234, 3234: base 85, 87, 86 (mean 86.0),
trained 92, 90, 92 (mean 91.3); difference per task +0.027, 95% CI [-0.0167, +0.0683]. Dev (213 tasks, used for
choosing): 104.0 to 112.3, +0.039 [+0.0016, +0.0767]. Both sets pooled, 413 tasks: +0.033 [+0.0048, +0.0613], a pool
that includes the selection set. Thinking on, temperature 1.0, top_p 0.95, 32768 max tokens, one answer per task, frozen
in `eval/FROZEN_SETTINGS.json`. Two answers that ended inside their reasoning count as fails. A mechanical declaration
fix applied to both models lifts each more than training did (official 98.0 vs 107.3): the trained model keeps that
habit.

## How to reproduce

Re-score every published answer on CPU and print every number (`run.command`):

```bash
cd competition/verilog && python3 results/rescore.py --out /tmp/verilog-rescore.json
```

Score a model on 2 GPUs (`finetune.eval_command`; base: `MODEL=nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`,
`REVISION=a9904d24bcc1d289a1950fa9d2b978c47cf903b9`; trained: `MODEL=oguzserdar/nemotron-lightning-verilog-sft`,
`REVISION=5ea3102abfde411be53b4f60b0f454cea706cd61`; `SEED` 1234, 2234 or 3234):

```bash
cd competition/verilog && python3 -m eval.run_eval --model $MODEL --model-revision $REVISION --tasks items/eval-seed5 --seed $SEED --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768 --max-requests 200 --used-for official
```

Train (`finetune.command`) after downloading the rows from the dataset repo into `competition/verilog/data/train/`.

## What it builds on

- [Icarus Verilog](https://github.com/steveicarus/iverilog) 13.0 (GPL-2.0-or-later), bundled prebuilt at
  `competition/verilog/third_party/icarus` with its source and licence.
- [STaR](https://arxiv.org/abs/2203.14465) and [rejection-sampling fine-tuning](https://arxiv.org/abs/2308.01825), as
  method ideas: train on the model's own verified answers.
- [vLLM](https://github.com/vllm-project/vllm) 0.32.0, from Halo's image.

The tasks, generator, benches and grader are our own; no task text comes from another benchmark.

## Limits

The official set alone does not exclude zero. Arms ran once each, and dev chose among them. The gain sits in
different families on dev and official. The general-ability check ran on the base model only. No RL step ran: Halo
refuses online GRPO for Nemotron-H, and its one Lightning offline GRPO recipe caps completions at 6,144 tokens. The
writeup (`competition/verilog/WRITEUP.md`) has per-family results, lengths, cost and every run.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @oguzserdar, 2026-12-03
