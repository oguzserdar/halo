# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-nemotron
- Model: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16 (revision a9904d24bcc1d289a1950fa9d2b978c47cf903b9)
- Best-use tracks: modal, nebius, openrouter
- Team lead: @oguzserdar
- Branch of the public fork that holds the final code: ft-nemotron-verilog

## Submitted model: offline GRPO round 1 on the SFT model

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
- Disclosure: 141 of the 213 dev tasks were items of an earlier official set (eval-seed2), retired when the sets
  were regenerated.
- Evals ran on Modal with the same launcher, image, code export and plans as every other number; only the model path
  changed.
- Not submitted: GRPO round 2 (dev 115), an in-distribution model (dev 89, 0 cut-offs) and part B, SFT on
  simulator-verified traces including Nemotron 3 Ultra passes, then GRPO (dev 113, debounce 7 to 13 of 38); details
  in the writeup.

## What changed and why

The task is writing a Verilog module from a spec; the Icarus Verilog simulator decides each answer. Training uses 14
circuit families; dev and official scores come from 6 other families, val from 3 more, so the gain measured is
transfer. Two stages:

- **Stage 1, SFT (not submitted on its own).** The base model answered 600 generated training questions 4 times each
  with thinking on; the 1,491 answers that pass every check were trained whole, reasoning included (base-model output
  only). LoRA rank 64, one epoch, packing, expert parallel 2 on 2x H200: 158 steps, run 20261205-193526-7ee1f3.
  Recipe: `configs/sft-lightning-verilog-lora-v3full.yaml`. Mixes with Kimi-K3.1-Pro traces scored below base on dev;
  mixes with gpt-oss-120b answers scored within seed noise of the own-traces runs (manifest notes).
- **Stage 2, offline GRPO round 1 (the submitted model).** On the SFT model, LoRA r16 on one H200, DAPO loss, 176
  steps, binary simulator reward. Recipe: `configs/offline-grpo-lightning-verilog-lora-h200.yaml`.

## Result

Official set (200 tasks; scored only on base, the SFT model and the submitted model, each after it was chosen on dev), seeds 1234, 2234, 3234: base 85, 87, 86 (mean 86.0),
submitted model 104, 96, 98 (mean 99.3); paired bootstrap per task +0.067 [+0.017, +0.117]. Dev (213 tasks, used for
choosing) seed 1234: base 102, submitted model 121. Thinking on, temperature 1.0, top_p 0.95, 32768 max tokens, one
answer per task, frozen in `eval/FROZEN_SETTINGS.json`.

The SFT stage alone scored official 92, 90, 92 (mean 91.3; +0.027 [-0.0167, +0.0683] over base) and dev 104.0 to
112.3 over 3 seeds. A mechanical declaration fix applied to both base and SFT models lifts each more than SFT did
(official 98.0 vs 107.3).

## How to reproduce

Re-score every published answer on CPU and print every number (`run.command`):

```bash
cd competition/verilog && python3 results/rescore.py --out /tmp/verilog-rescore.json
```

Score a model on 2 GPUs (`finetune.eval_command`; base: `MODEL=nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`,
`REVISION=a9904d24bcc1d289a1950fa9d2b978c47cf903b9`; submitted: `MODEL=oguzserdar/nemotron-lightning-verilog-grpo`,
`REVISION=5d918b7c666320912a4df746b770eaecf49bbe8a`; `SEED` 1234, 2234 or 3234):

```bash
cd competition/verilog && python3 -m eval.run_eval --model $MODEL --model-revision $REVISION --tasks items/eval-seed5 --seed $SEED --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768
```

Train the GRPO stage (`finetune.command`): it downloads the round-1 groups from the dataset repo into
`competition/verilog/data/grpo-r1/` and runs Halo's offline GRPO on the SFT model. The SFT stage: download
`train/lightning_sft_thinking_v3full.jsonl` into `competition/verilog/data/train/`, then
`torchrun --nproc_per_node=2 scripts/training/sft.py competition/verilog/configs/sft-lightning-verilog-lora-v3full.yaml`.

## What it builds on

- [NVIDIA Nemotron 3.5 Lightning 30B-A3B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16),
  the base model.
- [Icarus Verilog](https://github.com/steveicarus/iverilog) 13.0 (GPL-2.0-or-later), bundled prebuilt at
  `competition/verilog/third_party/icarus` with its source and licence.
- [STaR](https://arxiv.org/abs/2203.14465) and [rejection-sampling fine-tuning](https://arxiv.org/abs/2308.01825), as
  method ideas: train on the model's own verified answers.
- [GRPO](https://arxiv.org/abs/2402.03300) and the [DAPO](https://arxiv.org/abs/2503.14476) loss, through Halo's
  offline GRPO trainer.
- [vLLM](https://github.com/vllm-project/vllm) 0.32.0, from Halo's image.

The tasks, generator, benches and grader are our own; no task text comes from another benchmark.

## Limits

With the same declaration repair applied to every model (a measurement, not the eval), base scores 98.0, the SFT
model 107.3 and the submitted model 105.7: the GRPO step gains nothing over SFT beyond that habit. GRPO raised the share of answers cut at 32768 tokens (official 122 of 600, against 82 of 599 for the SFT model): the
gain is correctness, not shorter thinking. Against the SFT model alone the official interval touches zero (+0.040
[-0.002, +0.082]). Dev chose among arms that each ran once. The general-ability check ran on the base model only. Two
later trials (GRPO round 2, an in-distribution model) lost on dev and are not submitted. The writeup
(`competition/verilog/WRITEUP.md`) has per-family results, lengths, cost and every run.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @oguzserdar, 2026-12-03
