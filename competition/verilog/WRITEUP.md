# Nemotron 3.5 Lightning writes more correct Verilog after LoRA SFT on its own traces and one round of offline GRPO

**Official test: base 86.0 → 99.3** (seeds 104 / 96 / 98; 200 simulator-judged tasks from 6 circuit families the model
never trained on).

- **Model:** [oguzserdar/nemotron-lightning-verilog-grpo](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-grpo)
  (revision `5d918b7c`). It is `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` (revision `a9904d24`), a hybrid
  Mamba and mixture-of-experts thinking model (30B total, about 3B active), after LoRA SFT on its own verified traces
  and one round of offline GRPO with a simulator reward, both trained with Halo.
- **Data:** [oguzserdar/nemotron-lightning-verilog-sft-data](https://huggingface.co/datasets/oguzserdar/nemotron-lightning-verilog-sft-data):
  - the SFT rows;
  - the GRPO groups (`grpo-r1/`);
  - every scored answer.
- **Code:** [github.com/oguzserdar/halo, branch ft-nemotron-verilog](https://github.com/oguzserdar/halo/tree/ft-nemotron-verilog/competition/verilog).

Track ft-nemotron, White Circle Halo Competition. Team lead: @oguzserdar. The earlier SFT-only model
([oguzserdar/nemotron-lightning-verilog-sft](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-sft),
official 91.3) is the starting point of the GRPO step; its story follows below as history.

## The submitted model: one round of offline GRPO on top of SFT

The submitted model is now [oguzserdar/nemotron-lightning-verilog-grpo](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-grpo)
(revision `5d918b7c`). It is the SFT model described below after one round of offline GRPO with Halo.

**Data.** 387 groups with 1,402 completions in total: 580 passes and 122 answers cut off at 32,768 tokens.
- Every completion is base Lightning's own thinking-on answer to a training question, sampled on Nebius at the eval
  settings with no system prompt, so the groups are off-policy for the SFT start.
- Reward is binary: 1.0 for a full simulator pass, 0.0 for anything else. Cut-offs and loops stay in as negatives.
- A pass longer than the 16,384-token cap is left out, so no pass is cut and still rewarded.
- `check_grpo_thinking.py` checked that every completion trains exactly the model's sampled tokens under Halo's
  tokenization.

**Recipe.** Offline GRPO with LoRA:
- LoRA r16 / alpha 32 on the attention, Mamba and expert projections, at expert parallel 1;
- dapo loss with z-norm advantages, `min_log_prob` -3;
- KL 0.015 to the adapter-off reference;
- lr 1.5e-5, gradient accumulation 16, 2 epochs, 176 steps;
- one H200 on Hugging Face Jobs, 5,317 s.

The config is `configs/offline-grpo-lightning-verilog-lora-h200.yaml`, the groups are built by
`build_grpo_thinking.py`, and the job scripts are in `modal/hf_grpo_job.sh` and `modal/hf_eval_job.sh`.

**Evals.** They ran on Modal with the same launcher, vLLM image, code export and plans as every other number here;
only the model path changed (`modal/plans/evals9`).

| | official s1234 | s2234 | s3234 | mean | dev s1234 |
|---|---|---|---|---|---|
| base | 85 | 87 | 86 | 86.0 | 102 |
| SFT (below) | 92 | 90 | 92 | 91.3 | 110 |
| **GRPO round 1** | **104** | **96** | **98** | **99.3** | **121** |

**Paired item-clustered bootstrap on official** (seed 0, 10,000 resamples; `results/rescore.py` reproduces all of it):
- vs base: +0.067 [+0.017, +0.117]. Unlike the SFT model's official-only interval, this one excludes zero.
- vs the SFT model: +0.040 [-0.002, +0.082].

**What did not work.**
- The gain is not shorter thinking: more answers hit the 32,768-token cap. On official that is 122 of 600, against 82
  of 599 for the SFT model; on dev 44 against 20.
- Distilling a system prompt of Verilog rules was dropped: in every passing training trace the model cited the prompt
  ("the rules say"), so the traces could not be trained without it.
- **GRPO round 2** (round-1 model's own answers on training tasks, 60 steps) scored 115 on dev seed 1234, below round
  1's 121: seqdetect rose from 7 to 14 of 49, but debounce (7 to 3), gray, hamming and randfsm each fell by 3. No
  official run. Answers: `results/answers/grpor2step60-dev-s1234.jsonl`, scored by `results/rescore.py`
  (`trials_dev_s1234`).
- **An in-distribution model was tried and lost.** It is reported here as a negative result.
  - **Data:**
    - fresh-seed training items of the test task types (seqdetect, randfsm, and an extended debounce family with long
      or asymmetric thresholds and an optional enable), with every dev or official functional match removed
      (funcdedupe; 0 matches left);
    - the window and edge families (built after looking at dev failures);
    - round-2 training-family groups.
  - **Shaping:** a Kimi k1.5-style length term in each group (shorter passes score higher, cut-offs -0.5); verified
    passes longer than 16,384 tokens kept as budget-truncated copies (thinking cut at a paragraph break 8-12k tokens
    in, own answer kept); 787 groups (part counts in the dataset's `trials/indist/mix.manifest.json`), 312 GRPO steps
    from round 1.
  - **Dev seed 1234: 89** (round 1: 121; base: 102), with **0** answers cut at 32k: absdiff 13/16, debounce 2/38,
    gray 31/37, hamming 6/19, randfsm 35/54, seqdetect 2/49. It stopped running out of tokens but got fewer answers
    right; the length term and the truncated passes are the likely cause, untested on their own. No official run.
    Answers: `results/answers/indist312-dev-s1234.jsonl` (`results/rescore.py`, `trials_dev_s1234`).
  - **Engine:** this dev ran on one H200 in the same Halo vLLM image (tensor parallel 1 instead of 2).
- **Rationalization (STaR) rows were not used.** The round-1 model wrote its own reasoning with a verified module as a
  hint: either a pass of Nemotron 3 Super or Ultra (Nebius, OpenRouter) or the item's reference module. Its passes
  referred to the hint ("the reference module", "the provided code"), so none could be trained as its own reasoning
  (row manifest: the dataset's `trials/star/`).

## The result in one paragraph

The task is writing a Verilog module from a spec, and the Icarus Verilog simulator decides every answer. Training
used 14 circuit families; every dev and official score here comes from 6 other families the model never trained on
(gray, randfsm, seqdetect, debounce, hamming, absdiff), and val from 3 more, so any gain is transfer to new kinds of
circuit. The base model answered 600
training questions 4 times each with thinking on, the simulator kept the 1,491 answers that pass, and one epoch of
LoRA SFT on those whole traces (reasoning included) is the submitted model. On the 200-task official set, scored on the
chosen model only, the base passes 85, 87 and 86 tasks at seeds 1234, 2234 and 3234 and the trained model
92, 90 and 92: means 86.0 and 91.3, +2.7 points per 100 tasks, 95% interval [-1.67, +6.83]. Every seed went up. On the
213-task dev set used for choosing, 3 seeds, the base averages 104.0 and the trained model 112.3: +3.9 points
[+0.16, +7.67]. Pooled over the 413 tasks of both sets the gain is +3.3 points [+0.48, +6.13]; 1.0% of bootstrap
resamples are at or below zero, though the pool includes dev, the set used for choosing. The gain is small and
consistent in sign on every seed of both sets; the official set alone does not exclude zero. A mechanical fix for one declaration habit lifts both models by more than training did,
and the trained model still has the habit.

![Base vs trained, tasks passed per seed, official and dev](charts/per-seed.png)

## How the numbers were kept honest

- Training and scoring families are disjoint: 14 circuit families for training, 6 others for dev and official, 3 more
  for val, with a checker (`isolation.py`) that compares every held-out item to the training text, function and state
  machine.
- The eval settings were frozen from the base model's dev seed 1234 run at these settings, before the official set was scored, and the
  official set was scored on the base and the one chosen model only.
- Every training arm and every measured eval run is reported below, including the arms that did worse.
- Intervals resample tasks, keeping a task's seeds together. The official set alone does not exclude zero; the pooled
  413-task interval does, and that pool includes dev, the set used to choose the model.
- Every published number was recomputed from the raw answer files with separately written code, and matched; the
  published answers re-score with one CPU command (`results/rescore.py`).

## What is new here, and what is not

Training a model on its own verified outputs is known: STaR (arXiv 2203.14465), rejection-sampling fine-tuning
(arXiv 2308.01825) and ReST-EM (arXiv 2312.06585). That a student can learn worse from a stronger teacher's traces
than from text close to its own distribution is also reported: arXiv 2502.12143 and 2502.18001 on teacher strength,
arXiv 2402.11192 and 2402.13669 on distribution gap. Our runs agree with that line of work. RFT reports that pooling
reasoning paths from several models helped; in our runs no mix with another model's traces beat the model's own traces
alone (the Kimi-K3.1-Pro mixes scored clearly lower, the gpt-oss-120b mixes within seed noise), so on that point our
setting does not show the pooling gain.

What this entry adds is a measured case of it: a 30B-total, 3B-active hybrid Mamba-MoE thinking model; Verilog judged
by a simulator; scores on circuit families held out from training; and every arm scored with the same frozen
grader. Each arm ran once. Nothing here separates seed noise inside one arm from a real difference between two arms
that are close.

## Data card

- **Questions.** 600 training questions from our own generator (`python3 generate.py`), items/train-seed1, 14
  families: bitcount, compare, counter, crcstep, handshake, lfsr, prienc, satarith, shifter, shiftreg, thermo,
  traffic, vending, zerocount. Every generated item is checked by the simulator against a reference design and a
  bench that catches planted bugs. No task text comes from VerilogEval or any other benchmark.
- **Held out.** Dev (items/dev-0b63d4ba, 213 tasks), official (items/eval-seed5, 200 tasks) and val
  (items/val-seed4, 100 tasks: bitfield, constdiv, oneshot) use families absent from training. Disclosure: 141 of the
  213 dev tasks were items of an earlier official set (eval-seed2), retired when the sets were regenerated
  (`row_sources` in items/dev-0b63d4ba/manifest.jsonl); eval-seed5, the official set used here, was generated then. `isolation.py`
  checks every held-out set against training text, function and state machine (reports in
  data/isolation-report.json and data/isolation-report-pool.json).
- **Answers.** The base model, thinking on, 32,768 max tokens, temperature 1.0, top_p 0.95, served by vLLM 0.32.0 on
  Modal, 4 answers per question (2,400). This sampling ran with seed 1234 before the rule that keeps 1234, 2234 and
  3234 for scoring only; it touched training questions only, disjoint from every scored set, and was not redone.
- **Rows.** The 1,491 answers that pass every check, kept whole: reasoning and final answer as the model emitted
  them. 531 of the 600 questions have at least one passing answer. Rows per family range from 15 (handshake) to
  291 (compare). Trace length: median 5,025 tokens, 90th percentile 14,509, longest 32,441.
- **Sources.** Base-model output only. No row comes from a closed model, a teacher or a human edit. Rows, manifest
  (rows sha256 `9b5a9250...`) and the 2,400 answers they were picked from are in the dataset repo,
  [oguzserdar/nemotron-lightning-verilog-sft-data](https://huggingface.co/datasets/oguzserdar/nemotron-lightning-verilog-sft-data).

## Recipe

`configs/sft-lightning-verilog-lora-v3full.yaml`: LoRA rank 64, alpha 128, on the attention, Mamba and expert
projections; learning rate 1e-4, cosine, 8 warmup steps; one epoch; best-fit packing to 34,304 tokens, which never
splits a row; completions only in the loss; expert parallel 2 on 2x H200. 158 steps in 17.1 minutes, run
20261205-193526-7ee1f3, checkpoint 158.

## Eval

`eval/FROZEN_SETTINGS.json` fixes the settings: thinking on, 32,768 max tokens, temperature 1.0, top_p 0.95, one answer
per task, prompt v2. They were frozen from the base model's dev seed 1234 run at these settings, before the official set was
scored. A
pass means the answer was not cut at the token limit, has a module, compiles with `iverilog -g2012` and passes every
check of the task's bench. An empty answer counts as a fail. Twice an answer ended inside its reasoning with no final
answer (HTTP 200, finish reason stop, no content): one base answer on official seed 1234 and one trained-model answer
on official seed 3234. Each is counted as a fail and was not sent again, since a resend would replace a fail the model
caused with a fresh draw.

Dev was used to choose the checkpoint and to compare arms, so it is biased toward the arm that won there. The
official set was scored once per seed, on base and on the chosen model only, after the choice. One later candidate,
v6, was trained after the first official seed had run; it was judged on dev only, lost there, and never touched the
official set. The official set is the clean estimate.

## Results

The official set's three seeds cost $18.91 as billed, base and trained model together. All numbers below are
recomputed from the published answers by `results/rescore.py` (CPU, 2.6 minutes on a laptop).

### Base and submitted model

| Set | Seeds | Base | Trained | Difference per task, 95% CI |
|---|---|---|---|---|
| Official, 200 tasks | 1234, 2234, 3234 | 85, 87, 86 (mean 86.0) | 92, 90, 92 (mean 91.3) | +0.027 [-0.0167, +0.0683] |
| Dev, 213 tasks | 1234, 2234, 3234 | 102, 105, 105 (mean 104.0) | 110, 115, 112 (mean 112.3) | +0.039 [+0.0016, +0.0767] |
| Dev and official pooled, 413 tasks | 3 each | | | +0.033 [+0.0048, +0.0613] |
| Val, 100 tasks | 1234 | 65 | 74 | +0.09 [-0.02, +0.20] |

The interval resamples tasks (10,000 resamples, seed 0) over each task's mean difference across its seeds, so the
seeds of one task stay together. A McNemar test over the pooled task-seed pairs would treat repeated seeds of one
task as independent, so it is not used.

Tasks passed at least once and every time, 3 seeds: dev any 144 vs 156, all 65 vs 67; official any 124 vs 127, all
46 vs 50.

### Per family

Passes summed over the 3 seeds, base vs trained.

| Family | Dev tasks | Dev base | Dev trained | Official tasks | Official base | Official trained |
|---|---|---|---|---|---|---|
| absdiff | 16 | 41 | 42 | 3 | 8 | 8 |
| debounce | 38 | 10 | 22 | 12 | 3 | 2 |
| gray | 37 | 97 | 97 | 14 | 40 | 35 |
| hamming | 19 | 41 | 45 | 9 | 23 | 24 |
| randfsm | 54 | 105 | 104 | 96 | 171 | 191 |
| seqdetect | 49 | 18 | 27 | 66 | 13 | 14 |

The gain does not sit in the same family on both sets. On dev it is debounce and seqdetect, the two families where
the base model most often runs out of tokens. On official it is randfsm (+20), debounce and seqdetect are flat, and gray loses 5. The
official set's family mix differs from dev's (96 of its 200 tasks are randfsm).

### Answer length

Completion tokens, all answers summed over seeds.

| | Answers | Median | <2k | 2-4k | 4-8k | 8-16k | 16k-32,767 | cut at 32,768 |
|---|---|---|---|---|---|---|---|---|
| Base, dev | 639 | 10,054 | 45 | 73 | 158 | 126 | 145 | 92 |
| Trained, dev | 639 | 9,594 | 47 | 65 | 172 | 139 | 150 | 66 |
| Base, official | 599 | 8,252 | 15 | 66 | 215 | 111 | 106 | 86 |
| Trained, official | 599 | 8,170 | 15 | 59 | 226 | 124 | 93 | 82 |

On dev the trained model is cut at the token limit less often (92 to 66 answers of 639), most of it in seqdetect
and debounce. On official the cut count barely moves (86 to 82 of 600). The length distribution otherwise barely
changes: training on the model's own traces kept its reasoning length.

### The declaration habit

Many failures of both models are one habit: an output declared in the port list and declared again as `reg` in the
body, or assigned in an always block while declared as a wire. `train_intake.repaired_answer` (built on
`decl_repair.py`) fixes only that declaration, and only in answers whose compile errors are these two alone, then the
answer is scored again. Applied alike to both models, as a measurement:

| Set | Base | Base, fixed | Trained | Trained, fixed | Gap as scored | Gap with the fix |
|---|---|---|---|---|---|---|
| Official (mean of 3 seeds) | 86.0 | 98.0 | 91.3 | 107.3 | +0.027 [-0.0167, +0.0683] | +0.047 [+0.0033, +0.0900] |
| Dev (mean of 3 seeds) | 104.0 | 116.0 | 112.3 | 123.3 | +0.039 [+0.0016, +0.0767] | +0.034 [-0.0063, +0.0751] |
| Pooled, 413 tasks | | | | | +0.033 [+0.0048, +0.0613] | +0.040 [+0.0105, +0.0702] |

The fix lifts each model by 8 to 17 tasks per seed, more than training lifted the base. The gap between the models
stays about the same on dev (+0.039 to +0.034, whose interval then includes zero) and widens on official (+0.027
to +0.047), so the training gain is not explained by this habit: the trained
model still has it, slightly more often than the base. This is the largest cheap gain left on the table, and SFT on
traces that contain the habit does not remove it.

## Every training run

Dev seed 1234 of every run scored at the frozen settings (32,768 tokens, thinking on), recomputed from the published
answers. One run per arm; "ckpt" is the training step. Several arms show more than one checkpoint, and a reader
should compare an arm's best to base with that selection in mind. Base alone gives 102, 105 and 105 on the three dev
seeds.

| Run | Training rows | Dev s1234 (213) | With the declaration fix |
|---|---|---|---|
| Base | | 102 | 111 |
| SFT v2, mostly teacher | 143 own + 1,257 Kimi-K3.1-Pro | 89 / 74 / 76 (ckpt 38 / 76 / 114) | 92 / 75 / 80 |
| SFT v4, own + teacher mix | 383 own + 443 Kimi-K3.1-Pro (max effort) | 92 / 93 (ckpt 26 / 52) | 99 / 96 |
| SFT v5, own + repairs + gpt-oss | 2,901 rows: 1,781 own (599 Modal, 1,182 Nebius), 991 declaration repairs, 129 gpt-oss-120b | 104 / 101 (ckpt 216 / 431) | 111 / 108 |
| v3gptoss, own + gpt-oss | v3full's rows + gpt-oss-120b on hard questions | 106 (ckpt 194) | 112 |
| SFT v3, own, small | 383 own | 107 / 105 (ckpt 19 / 38) | 115 / 114 |
| **v3full, own (submitted)** | 1,491 own | 99 / **110** (ckpt 79 / 158) | 112 / 122 |
| v6, v3full at learning rate 1.5e-4 | 1,491 own | 107 (ckpt 158) | 123 |

Other measured runs, all in `results/answers` and re-scored by `results/rescore.py`:

| Run | Set and settings | Base | Run |
|---|---|---|---|
| v3full ckpt 79 | dev seeds 2234, 3234 (frozen settings) | 105, 105 | 109, 104 |
| SFT v3 ckpt 19 | dev seeds 2234, 3234 | 105, 105 | 105, 105 |
| SFT v3 ckpt 19 | val seed 1234 | 65 | 73 |
| SFT v2 ckpt 38 | val seed 1234 | 65 | 61 |
| v3full ckpt 158 / v3gptoss ckpt 194 | 157 hard training questions, seed 6206 | 47 | 61 / 69 |
| base, thinking off | dev seed 1234, 32,768 tokens | | 70 |
| base / SFT v1 (1,762 Kimi-K3.1-Pro rows without returned reasoning) | dev seed 1234, thinking off, 8,192 tokens, temperature 0.8 | 60 | 54 |
| base, stopped early | dev seed 1234, thinking on, 16,384 tokens, temperature 0.8: 76 of 213 answers | | 47 |

The hard-question probe is the one place a gpt-oss mix beat the own-traces model: on training questions the base
rarely solved, the arm that added gpt-oss-120b answers to exactly those questions passed 69 of 157 against v3full's
61. On the held-out dev set it scored 106 to v3full's 110. One launch failed at container start and one v3full
attempt was stopped by a memory guard before any save; neither produced a model.

Consistent with prior findings that students learn best from data close to their own distribution (arXiv 2402.11192,
2402.13669) and that stronger teachers do not always make better students (arXiv 2502.12143, 2502.18001), in our
setting the mixes with Kimi-K3.1-Pro traces scored clearly below base (74 to 93 against 102 on dev seed 1234), while
the mixes with gpt-oss-120b answers (101, 104, 106) landed near base and below the submitted own-traces run (110); base
alone spans 102 to 105 across seeds, so those gaps are within seed noise. No teacher mix beat training on Lightning's
own passing traces (one training run per arm). In SFT v2 the reasoning got shorter, compile errors fell and
wrong-but-compiling designs rose: the model learned to stop thinking.

### Negative results

- **v5** added 991 answers whose declaration was repaired by `decl_repair.py`, plus gpt-oss-120b answers on questions
  the base never solved. It cut redeclaration failures by more than half, but wrong-logic failures rose (37 to 51 at
  ckpt 216 vs v3full), and it scored 104 and 101 against v3full's 110. In most repair rows the reasoning still drafts
  the declaration the fix removed, so the row teaches a reasoning-answer mismatch. That this mismatch caused the drop
  is a hypothesis only: one run, and no ablation separates the repairs from the gpt-oss rows. arXiv 2502.07374 reports
  that reasoning-content mismatch barely hurts when the structure is right, which argues against it.
- **v6** changed one thing on v3full, the learning rate (1.0e-4 to 1.5e-4). Its pre-set gate was 116 on dev seed 1234;
  it scored 107 (v3full 110), so it stopped and v3full stayed. With the declaration fix it scores 123 to v3full's
  122: the two are within noise of each other.

## Cost

Modal, all spend ever: $214.00 of the $220 limit (`modal/budget-ledger-2026-12-05.json`), settled to Modal's billing
report apart from five early holds booked at their upper bound ($18.68 of it). The table splits the first $194.99,
spent by the SFT submission; the $19.01 after it are the GRPO evals and CPU merge jobs.

| Item | Modal |
|---|---|
| All SFT runs (10 launches, render gates included) | $35.49 |
| All sampling and evals (training answers, dev, val, official, every arm) | $131.27 |
| Outside the chip ledger lines (work through 4 Dec before the ledger existed, the speedup entry's 7 Dec tests, CPU checks) | $28.23 |

The submitted run's training cost $4.88. Nebius Token Factory, summed from each run's own billing summary: $50.63
(Kimi-K3.1-Pro teacher runs and probes $20.91, the teacher bake-off $1.54, Lightning resampling for v5 $24.64,
gpt-oss-120b $3.54; a few unanswered requests are booked at their worst case). None of that output is in the
submitted model's data. Later Nebius use (the round-1 GRPO groups, the Super hints) is not totalled here.

Hugging Face Jobs: $136.04 in credits over 21 jobs (`results/costs/hf-jobs.json`): GRPO round 1 $7.38, round 2 $2.54,
the in-distribution run $14.71, the rest sampling and short test jobs. Brev: about $91 in credits (`results/costs/brev-ledger.md`,
an estimate from box times).

## Why RL came second, and what comes next

The plan was offline GRPO with the simulator as reward, SFT first. Three facts in Halo at base commit `2e91de0e`
decided it:

- Online and async GRPO are refused for Nemotron-H in code: the family spec carries a `weight_sync_refusal`
  (`halo/models/moe/family_specs.py`, NEMOTRON_H) because no online weight update into either rollout engine has
  been validated (`agent-docs/models/nemotron-h.md`, "RL weight sync"). Environmental GRPO goes through the same
  weight push.
- The online and environmental GRPO examples cover other families only: `examples/grpo/online/` has gemma4, gptoss,
  muse_glimmer, qwen3, qwen3_5 (Qwen3.6) and whitecircle recipes; `examples/grpo/environmental/` has gemma4, gptoss,
  inkling2, muse_glimmer, qwen3_5 and qwen4_exp (Qwen3.8-Flash-Next). None is for Nemotron-H.
- For Lightning only offline GRPO exists: `examples/grpo/offline/nemotron_h/offline-grpo-nemotron-3.5-lightning-gsm8k-ep8.yaml`,
  a GSM8K recipe, full fine-tune on 8 GPUs at expert parallel 8, with `max_completion_length: 6144`. Halo truncates
  a longer completion and gives it no end of sequence (`agent-docs/training-methods/grpo/offline.md`). Half of our
  2,400 graded training answers (1,193) are longer than 6,144 tokens and 263 reach 32,768, and the budget did not
  cover measuring the recipe at our lengths on our 2 GPUs.

Update: offline GRPO did run, with LoRA on one H200 and a 16,384-token completion cap, and it is the submitted model
(above). The data for it already existed: thousands of answers with a pass or fail from the testbench, which is what
offline GRPO trains on. The next step is offline GRPO with the Icarus reward once the tooling covers 10k to 32k-token
thinking traces, and a reward term or data filter aimed at the declaration habit above.

## Limits

- One training run per arm; most arm comparisons on dev use one seed (v3 ckpt 19 and v3full ckpt 79 have three).
- The general-ability check (IFEval, MMLU-Pro, GSM8K, BFCL) ran on the base model only, not on the trained model.
- The hand-written held-out tasks and the eval-params split (training families at held-out sizes) were not scored.
- One 32k thinking-on eval seed takes about 17 to 25 minutes on 2x H100.

## Reproduce

- Re-score the published answers (CPU): `cd competition/verilog && python3 results/rescore.py`
- Score a model (2 GPUs): `cd competition/verilog && python3 -m eval.run_eval --model $MODEL --model-revision $REVISION
  --tasks items/eval-seed5 --seed $SEED --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768
  --max-requests 200 --used-for official`
- Train: download `train/lightning_sft_thinking_v3full.jsonl` from the dataset repo into
  `competition/verilog/data/train/` (the rows are not in git, for size), then from the Halo checkout root on 2x H200:
  `torchrun --nproc_per_node=2 scripts/training/sft.py
  competition/verilog/configs/sft-lightning-verilog-lora-v3full.yaml --output_dir=<run>/sft`

## Platforms used

Costs come from files: Modal from `modal/budget-ledger-2026-12-05.json` (settled from Modal's billing report), Hugging
Face Jobs from `results/costs/hf-jobs.json` (running time × flavor price), Brev from `results/costs/brev-ledger.md`
(estimated from box start and stop times).

**White Circle Halo.** The trainer for every SFT and GRPO run (LoRA, expert parallel, the render gate's token checks,
offline GRPO with merged expert LoRA on save).

**Modal: SFT training and every reported number of the submitted model.**
- SFT on 2x H200 in Halo's hopper image.
- Every dev, val and official number of the submitted model and the base model, in Halo's own vLLM 0.32.0 image on 2x
  H100.
- CPU jobs: checkpoint copies from the Hub and the GRPO adapter merges.
- Every paid launch is refused before anything is rented if the frozen settings are not committed, the code export
  differs from the commit, or its worst case does not fit the budget ledger. That guard refused the last trial's dev
  eval, so it ran on Brev.
- Merging the expert LoRA: Halo's streaming merge names expert tensors by module path (`model.layers…`), while every
  Nemotron-H checkpoint stores them as `backbone.layers…`. The merge job (`modal/modal_merge_adapter.py`) renames the
  base, runs Halo's merge unchanged and renames back, so later rounds saved only their adapter.
- Spend: $214.00 in the ledger.

**Hugging Face Jobs: GRPO training and on-policy sampling.**
- GRPO on 1x H200; sampling on 2x H200 with stock vLLM 0.32.0 (`modal/hf_sample_job.sh`).
- The Halo vLLM image could not be pulled there (Amazon ECR Public, HTTP 429), so sampling used the stock image. That
  needed `COPYFILE_DISABLE=1 --no-mac-metadata` (macOS `._*` files changed the isolation checker's hash) and a `git`
  install for the scorer. Stock-vLLM numbers are never compared with Modal numbers: round 1 scored lower on dev there.
- Spend: $136.04 of $150 in credits, 21 jobs.

**Nebius Token Factory.**
- Round 1's GRPO groups: base Lightning's own thinking-on answers on training tasks, with sampled token ids returned;
  only answers whose ids are the canonical encoding of the text became rows, each re-rendered and checked token for
  token (`check_grpo_thinking.py`).
- Earlier: the teacher arms (Kimi-K3.1-Pro, gpt-oss-120b) and Lightning resampling, none in the submitted model.
- Later: Nemotron 3 Super answers and probes of Super and Ultra, used only as hints for the rationalization trial.

**Brev: in-distribution sampling and its dev eval.**
- Nebius-provider 1x H200 boxes running Halo's vLLM image (tensor parallel 1; `modal/brev_sample.sh`): debounce
  sampling, the rationalization runs and the in-distribution model's dev eval.
- What went wrong: two providers failed to provision, Docker 29 rejects one-character container names, a 600 s
  request timeout is too short for a 32k answer on one GPU, stale stop timers stopped boxes mid-run, and restarted
  boxes came back unhealthy.
- Spend: about $91 of $100 in credits (estimate).

**Hugging Face Hub.**
- The public model was copied server-side from the private save repo, shard by shard, and size-checked before going
  public.
- The dataset holds the SFT rows, the round-1 groups, every scored answer (pinned by sha256 in
  `results/answers/sources.json`) and the trial manifests.

## Third-party materials

- Base model `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`, OpenMDW 1.1; the trained model and dataset carry the
  same licence.
- Icarus Verilog 13.0 (GPL-2.0-or-later), bundled prebuilt in `third_party/icarus` with its source and licence.
- vLLM 0.32.0, from Halo's image.
- Kimi-K3.1-Pro (moonshotai) and gpt-oss-120b (OpenAI) outputs, in the ablation arms only.
- The task generator, specs, benches and grader are this entry's own; no task text comes from another benchmark.

## References

- STaR, arXiv 2203.14465: https://arxiv.org/abs/2203.14465
- Scaling Relationship on Learning Mathematical Reasoning (RFT), arXiv 2308.01825: https://arxiv.org/abs/2308.01825
- Beyond Human Data (ReST-EM), arXiv 2312.06585: https://arxiv.org/abs/2312.06585
- Small Models Struggle to Learn from Strong Reasoners, arXiv 2502.12143: https://arxiv.org/abs/2502.12143
- Unveiling the Key Factors for Distilling Chain-of-Thought Reasoning, arXiv 2502.18001: https://arxiv.org/abs/2502.18001
- I Learn Better If You Speak My Language, arXiv 2402.11192: https://arxiv.org/abs/2402.11192
- Self-Distillation Bridges Distribution Gap in Language Model Fine-Tuning, arXiv 2402.13669: https://arxiv.org/abs/2402.13669
- LLMs Can Easily Learn to Reason from Demonstrations, arXiv 2502.07374: https://arxiv.org/abs/2502.07374
- Icarus Verilog 13.0: https://github.com/steveicarus/iverilog
