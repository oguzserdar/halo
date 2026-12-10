# Nemotron 3.5 Lightning writes more correct Verilog after LoRA SFT on its own traces and one round of offline GRPO

Nemotron Lightning passed **99.3 of 200** held-out Verilog tasks on average, up from **86.0**, across three seeds.

![Official set: base 86.0, after SFT 91.3, after SFT + GRPO 99.3, mean of 3 seeds with each seed shown](charts/official-three.png)

**One task, before and after.** Selection rule: the only official task that the base model and the SFT model fail
on all three seeds and the submitted model passes on all three (seqdetect `3db2ff49a40df447`). The spec asks for
`hit` to go high when the last four eligible input bits are 1000, with matches never overlapping. At seed 1234 the
simulator's verdict is base 286 of 320 checks, SFT 254 of 320, submitted model 320 of 320; only a full pass counts.

**One regression.** Selection rule: the only official task the submitted model fails on all three seeds while the
base model passes on all three (gray `b27ad1708452ea5e`, a 32-bit Gray-to-binary decoder). Base and SFT pass 830 of
830 checks; the submitted model's answer does not compile (Icarus: `syntax error` at line 8), because it declares a
variable inside an `always` block:

```verilog
    always @(*) begin
        dout[31] = din[31];
        integer i;
```

That is the declaration habit described under *The declaration habit*.

- **Model:** [oguzserdar/nemotron-lightning-verilog-grpo](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-grpo)
  (revision `5d918b7c`): `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` (revision `a9904d24`), a hybrid Mamba and
  mixture-of-experts thinking model (30B total, about 3B active), after LoRA SFT on its own verified traces and one
  round of offline GRPO with a simulator reward, both trained with Halo.
- **Data:** [oguzserdar/nemotron-lightning-verilog-sft-data](https://huggingface.co/datasets/oguzserdar/nemotron-lightning-verilog-sft-data):
  the SFT rows, the GRPO groups (`grpo-r1/`) and every scored answer.
- **Code:** [github.com/oguzserdar/halo, branch ft-nemotron-verilog](https://github.com/oguzserdar/halo/tree/ft-nemotron-verilog/competition/verilog).

Team lead: @oguzserdar · track ft-nemotron

Every dev and official task comes from a circuit family the model never trained on. We kept a testbench only if the
reference circuit passed and the bench caught constant outputs and planted bugs (`vgen/items.py`), and a task counts
only if every check passes. The setting is a thin one for code models: "Hardware code like Verilog constitutes a small
portion of training data, and few hardware benchmarks exist" (Pinckney et al., 2024, arXiv 2408.11053).

The earlier SFT-only model
([oguzserdar/nemotron-lightning-verilog-sft](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-sft),
official 91.3) is the starting point of the GRPO step. Three later trials did not beat the submitted model on dev;
they are reported in *Trials after the submitted model*.

## Method: the submitted model

Halo first trained Lightning on 1,491 of its own passing answers (SFT, described under *SFT stage*). A second stage
used simulator verdicts to reward correct circuits: one round of offline GRPO, below.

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
against base, the submitted model gained 6.7 tasks per 100 (95% CI +1.7 to +11.7). Its gain over SFT alone was 4.0
(−0.2 to +8.2).

**By family, official, passes summed over the 3 seeds** (`grpo176.official_per_family_3_seeds`):

| | answers | base | SFT | submitted |
|---|---|---|---|---|
| randfsm | 288 | 171 | 191 | 200 |
| seqdetect | 198 | 13 | 14 | 32 |
| gray | 42 | 40 | 35 | 33 |
| hamming | 27 | 23 | 24 | 24 |
| absdiff | 9 | 8 | 8 | 8 |
| debounce | 36 | 3 | 2 | 1 |

**With the same declaration repair applied to every model** (a measurement, not the eval; *The declaration habit*;
`grpo176.repaired_*`):

| official, mean of 3 seeds | as scored | repaired |
|---|---|---|
| base | 86.0 | 98.0 |
| SFT | 91.3 | 107.3 |
| submitted (GRPO) | 99.3 | 105.7 |

Repaired, the submitted model is +3.8 tasks per 100 over base (95% CI −1.0 to +8.7) and −0.8 against SFT (−5.2 to
+3.3). Once the same repair is applied to both, the GRPO step's gain over SFT disappears.

**Two notes on the submitted model.**
- Its gain is not shorter thinking: more answers hit the 32,768-token cap (official 122 of 600, against 82 of 599 for
  the SFT model; dev 44 against 20).
- Distilling a system prompt of Verilog rules was dropped: in every passing training trace the model cited the prompt
  ("the rules say"), so the traces could not be trained without it.

## Reproduce

- Re-score the published answers (CPU): `cd competition/verilog && python3 results/rescore.py`
- Score a model (2 GPUs): `cd competition/verilog && python3 -m eval.run_eval --model $MODEL --model-revision $REVISION
  --tasks items/eval-seed5 --seed $SEED --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768
  --max-requests 200 --used-for official`
- Train the GRPO step (one H200): `finetune.command` in `competition/submission.yaml` downloads the round-1 groups
  into `competition/verilog/data/grpo-r1/` and runs `scripts/training/grpo/offline.py
  competition/verilog/configs/offline-grpo-lightning-verilog-lora-h200.yaml`, starting from the SFT model.
- Train the SFT stage: download `train/lightning_sft_thinking_v3full.jsonl` from the dataset repo into
  `competition/verilog/data/train/` (the rows are not in git, for size), then from the Halo checkout root on 2x H200:
  `torchrun --nproc_per_node=2 scripts/training/sft.py
  competition/verilog/configs/sft-lightning-verilog-lora-v3full.yaml --output_dir=<run>/sft`

## Trials after the submitted model

Three trials tried to go further. None beat the submitted model on dev, so none got an official run, but each showed
something specific. Dev seed 1234, tasks passed by family; answers in `results/answers/`, scored by
`results/rescore.py` (`trials_dev_s1234`):

| | absdiff /16 | debounce /38 | gray /37 | hamming /19 | randfsm /54 | seqdetect /49 | total /213 | cut at 32k |
|---|---|---|---|---|---|---|---|---|
| base | 14 | 2 | 32 | 12 | 35 | 7 | 102 | 31 |
| SFT | 15 | 8 | 32 | 15 | 31 | 9 | 110 | 20 |
| **submitted (GRPO round 1)** | 14 | 7 | 34 | 18 | 41 | 7 | **121** | 44 |
| GRPO round 2 | 14 | 3 | 31 | 15 | 38 | 14 | 115 | 42 |
| in-distribution GRPO | 13 | 2 | 31 | 6 | 35 | 2 | 89 | 0 |
| part B: teacher SFT + GRPO | 13 | 13 | 31 | 11 | 34 | 11 | 113 | 13 |

- **GRPO round 2** trained the submitted model on its own answers to training questions (60 steps). seqdetect rose
  from 7 to 14.
- **In-distribution GRPO** added fresh training items of the test task types (every dev or official functional match
  removed by funcdedupe), a length term that scores shorter passes higher, and passes truncated to fit the 16k cap:
  787 groups (dataset `trials/indist/`), 312 steps. Cut-offs fell to 0 and accuracy fell with them, to 89. The
  length term over all answers is the likely cause; it was not tested on its own.
- **Part B** first ran SFT (199 steps) on 1,958 verified correct thinking traces for training items of the test task
  types: the model's own passes plus passes of Nemotron 3 Super (Nebius) and Nemotron 3 Ultra (OpenRouter), each
  checked by the simulator (verdicts: dataset `trials/partb/teacher-verdicts.json`). Then it ran GRPO in which only
  passes earn a length bonus and failures score 0 (285 groups, 138 steps; dataset `trials/partb/`). The model is
  public as a trial:
  [oguzserdar/nemotron-lightning-verilog-partb](https://huggingface.co/oguzserdar/nemotron-lightning-verilog-partb).
  Unlike the submitted model, its data includes another model's traces.

**What the trials found.** Counting task by task against the submitted model (tasks gained / lost), beside how much
the same model moves between two seeds:
- On one dev seed, the mixed-teacher trial (part B) passed 13 of 38 debounce tasks versus 7 for the submitted model
  (10 gained, 4 lost, beyond seed noise). Overall it passed 113 of 213 versus 121.
- Families with no rows in a mix drift down. hamming had no rows in any trial and only fell: 0 gained and 7 lost in
  part B, 0 / 12 in the in-distribution trial, 1 / 4 in round 2.
- Most other differences are within noise. Between two seeds of the same model, about 14 randfsm tasks flip each way,
  and dev totals move by 3 to 5.

**How they were judged.** Each trial was compared on one dev seed against 121, itself the best of several candidates
on one seed. By that bar 89 is a clear loss; 115 and 113 are not clear either way. The trials' devs ran on one H200
in the same Halo vLLM image (tensor parallel 1; the submitted model's on two H100s, tensor parallel 2).

**Rationalization rows** were also tried. The submitted model wrote its own reasoning given a verified module as a
hint, but its passes referred to the hint ("the reference module"), so none were trained as its own reasoning
(dataset `trials/star/`).

## The result in one paragraph

The task is writing a Verilog module from a spec, and the Icarus Verilog simulator decides every answer. Training used
14 circuit families; every dev and official score comes from 6 other families the model never trained on (gray,
randfsm, seqdetect, debounce, hamming, absdiff), and val from 3 more, so any gain is transfer to new kinds of circuit.
The submitted model was built in two steps, both from the base model's own verified answers:

- **SFT.** The base model answered 600 training questions 4 times each with thinking on; the 1,491 answers the
  simulator passed were trained whole, reasoning included, for one epoch. Official 92, 90, 92 (mean 91.3).
- **Offline GRPO, one round.** 387 groups of base answers to training questions, reward 1 for a full pass and 0
  otherwise. Official **104, 96, 98 (mean 99.3)**, against the base model's 85, 87, 86 (mean 86.0).

On official the GRPO model gains +6.7 tasks per 100 over base, 95% interval [+1.7, +11.7]: every seed is higher and
the interval excludes zero. Over the SFT model alone it gains +4.0 [-0.2, +8.2], so that second step is likely but
not established. The gain is correctness, not shorter answers: more answers reach the 32,768-token cap (122 of 600
official, against 82 of 599 for the SFT model). The chart below shows the SFT step.

![Base vs trained, tasks passed per seed, official and dev](charts/per-seed.png)

## How the numbers were kept honest

- Training and scoring families are disjoint: 14 circuit families for training, 6 others for dev and official, 3 more
  for val, with a checker (`isolation.py`) that compares every held-out item to the training text, function and state
  machine.
- The eval settings were frozen from the base model's dev seed 1234 run at these settings, before the official set was
  first scored. The official set was scored only on base, the SFT model and the submitted model, each after it was
  chosen on dev.
- Every training arm and every measured eval run is reported below, including the arms that did worse.
- Intervals resample tasks, keeping a task's seeds together. Against base, the submitted model gained 6.7 tasks per
  100 (95% CI +1.7 to +11.7); its gain over SFT alone was 4.0 (−0.2 to +8.2). For the SFT stage alone the official
  interval does not exclude zero.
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

What this entry adds is a measured case of it, in a setting built to be hard to fool:
- a 30B-total, 3B-active hybrid Mamba-MoE thinking model;
- every scored task from a circuit family absent from training, checked against training text, function and state
  machine (`isolation.py`);
- a grader that each task had to earn (reference passes, constants fail, planted bugs fail), with credit only for a
  full pass;
- eval settings frozen before the official set was first scored, and run seeds fixed in advance;
- every answer published, so every number re-scores on a CPU in about two minutes.

The trials add one finding beyond the submitted model: verified rows for a family lift that family on held-out tasks
of the same type, while families left out of the mix drift down. Each arm ran once, and most comparisons rest on one
dev seed.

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

## SFT stage: recipe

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
official set was scored once per seed, only on base, the SFT model and the submitted model, each after it was chosen
on dev. One later candidate,
v6, was trained after the first official seed had run; it was judged on dev only, lost there, and never touched the
official set. The official set is the clean estimate.

## SFT stage: results

Every table in this section compares base with the SFT model alone (v3full checkpoint 158), not the submitted model.
The SFT model's official seeds cost $18.91 as billed, base and SFT together. All numbers below are recomputed from
the published answers by `results/rescore.py` (CPU, 2.2 minutes on a laptop).

### What SFT alone changed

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

### Per family (SFT stage)

Passes summed over the 3 seeds, base vs SFT.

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

### Answer length (SFT stage)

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
own passing traces (one training run per arm). On dev seed 1234 the SFT v2 checkpoints wrote much shorter
answers (median 1,007 to 1,623 completion tokens against base's 10,459), had fewer compile errors (15 to 21 against
46) and more designs that compiled but failed simulation (103 to 113 against 34) (`results/rescore.py`, `runs`).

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

The selected SFT run cost $4.88 on Modal. Its GRPO stage cost $7.38 on Hugging Face Jobs. Sampling and evaluation
costs are separate (above and below).

Nebius Token Factory, summed from each run's own billing records: $62.06. Kimi-K3.1-Pro teacher runs and probes
$20.91, the teacher bake-off $1.54, gpt-oss-120b $3.54, Lightning resampling $24.64 and the long-family Lightning run
$11.43 (`results/costs/nebius-grpo-r1.json`); a few unanswered requests are booked at their worst case. The two
Lightning runs are base-model answers, and they became the submitted model's 387 GRPO groups; no teacher output is
in the submitted model's data. The Nemotron 3 Super answers for part B have no billing record here and are not
totalled.

Hugging Face Jobs: $144.26 in credits over 22 jobs (`results/costs/hf-jobs.json`): GRPO round 1 $7.38, round 2 $2.54,
the in-distribution run $14.71, part B's SFT and GRPO in one job $8.22, the rest sampling and short test jobs. Brev:
about $97 in credits (`results/costs/brev-ledger.md`, an estimate from box times). OpenRouter: $11.67 for the Nemotron
3 Ultra answers of part B, as billed to the team lead's account.

## Why RL came second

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

Offline GRPO then ran with LoRA on one H200 and a 16,384-token completion cap, and it is the submitted model. The data
for it already existed: thousands of answers with a pass or fail from the testbench.

## Still open

- **Length and accuracy together.** The submitted model's gain came with more cut-offs. Rewarding shorter answers
  among all answers removed the cut-offs but cost accuracy (in-distribution trial, 89); rewarding length among passes
  only kept more accuracy (part B, 113, with 13 cut-offs). A recipe that improves both is not found yet.
- **A mixed recipe that holds every family.** A family with no rows drifts down (hamming). The next try would give
  every test family rows and judge on three dev seeds.
- **The declaration habit** described in Results is still there.
- **GRPO over SFT.** The second step's official gain over the SFT model alone, [-0.2, +8.2], does not exclude zero,
  and with the declaration repair applied to both it is −0.8 (−5.2 to +3.3): repaired SFT scores 107.3 and repaired
  GRPO 105.7. What GRPO adds beyond fixing that habit is not shown.

## Limits

- One training run per arm; most arm comparisons on dev use one seed (v3 ckpt 19 and v3full ckpt 79 have three),
  including every trial after the submitted model.
- The trials' devs ran on one H200 (tensor parallel 1), the submitted model's on two H100s (tensor parallel 2), in the
  same Halo vLLM image and settings.
- The general-ability check (IFEval, MMLU-Pro, GSM8K, BFCL) ran on the base model only, not on the trained model.
- The hand-written held-out tasks and the eval-params split (training families at held-out sizes) were not scored.
- One 32k thinking-on eval seed takes about 17 to 25 minutes on 2x H100.

## Platforms used

Costs come from files: Modal from `modal/budget-ledger-2026-12-05.json` (settled from Modal's billing report), Hugging
Face Jobs from `results/costs/hf-jobs.json`, Brev from `results/costs/brev-ledger.md` (an estimate from box times),
Nebius from each run's billing summary.

**Nebius Token Factory: choosing a teacher, and the data of the submitted GRPO step.**
- **Teacher bake-off** (`results/bakeoff-nebius.json`, $1.55): six open models answered the same 100 training
  questions, scored by the simulator. Kimi-K3.1-Pro and Kimi-K3 passed 95, DeepSeek-V4-Pro 86, Nemotron 3 Ultra 82,
  Nemotron 3.5 Super-VL 67, GLM-5.3 57.
- **What it showed.** The top teacher by pass rate did not make the best training data for this model. SFT arms with
  Kimi-K3.1-Pro traces scored 74 to 93 on dev seed 1234, below base (102), while the model's own traces scored 110
  (*Every training run*). The submitted model therefore uses only its own answers.
- **The submitted GRPO step's data.** Base Lightning's own thinking-on answers to training questions, with the sampled
  token ids returned, became the 387 groups. Only answers whose ids are the canonical encoding of the text became
  rows, each re-rendered and checked token for token (`check_grpo_thinking.py`).
- **Nemotron 3 Super for part B.** 1,378 answers on training items of the test task types, 303 simulator passes, 294
  kept as SFT rows (dataset `trials/partb/teacher-verdicts.json`).
- **Spend.** $62.06 from billing records (*Cost*): the Lightning runs behind the 387 groups $36.07, the Kimi-K3.1-Pro
  runs $20.91, gpt-oss-120b $3.54, the bake-off $1.54. The Super answers have no billing record here and are not
  totalled.

**White Circle Halo.** The trainer for every SFT and GRPO run: LoRA, expert parallel, the render gate's token checks,
and offline GRPO with merged expert LoRA on save.

**OpenRouter: Nemotron 3 Ultra as a verified teacher for part B.**
- Nemotron 3 Ultra (`nvidia/nemotron-3-ultra-550b-a55b`) answered 1,519 training items of the test task types once
  each, at the frozen eval settings, with its full reasoning kept. Every item was cleared against the dev and official
  sets by functional dedupe.
- The simulator passed 986 of them (65%). 930 passes became SFT rows, each fitting 16,384 tokens and surviving a
  Lightning-tokenizer round trip: debounce 387, seqdetect 308, randfsm 235 (dataset
  `trials/partb/teacher-verdicts.json`).
- **What it enabled.** Ultra supplied 387 debounce rows, about half of part B's debounce rows, and part B's debounce on dev went from 7 to 13
  of 38 (10 gained, 4 lost against the submitted model). This is the clearest family-level gain in the entry, though
  part B as a whole did not beat the submitted model (*Trials after the submitted model*).
- **Spend.** $11.67.

**Modal: SFT training and every reported number of the submitted model.**
- SFT on 2x H200 in Halo's hopper image: 10 launches including render gates, $35.49; the submitted SFT run trained in
  17.1 minutes for $4.88.
- Every dev, val and official number of the submitted model and the base model, in Halo's own vLLM 0.32.0 image on 2x
  H100: sampling and evals $131.27 through the SFT submission.
- CPU jobs: checkpoint copies from the Hub, the GRPO adapter merges and the part B upload.
- Every paid launch is refused before anything is rented if the frozen settings are not committed, the code export
  differs from the commit, or its worst case does not fit the budget ledger.
- **A workaround we found.** Halo's streaming merge names expert tensors by module path (`model.layers…`), while every
  Nemotron-H checkpoint stores them as `backbone.layers…`, so expert LoRA did not merge. The merge job
  (`modal/modal_merge_adapter.py`) renames the base, runs Halo's merge unchanged and renames back. With it, every
  later round saved only its adapter (about 0.9 GB) and was merged on CPU.
- **Spend.** $214.00 in the ledger.

**Hugging Face Jobs: GRPO training and on-policy sampling.**
- GRPO on 1x H200 (round 1, round 2, the in-distribution trial, part B's SFT and GRPO in one job); sampling on 2x H200
  with stock vLLM 0.32.0 (`modal/hf_sample_job.sh`).
- The Halo vLLM image could not be pulled there (Amazon ECR Public, HTTP 429), so sampling used the stock image, with
  `COPYFILE_DISABLE=1 --no-mac-metadata` (macOS `._*` files changed the isolation checker's hash) and a `git` install
  for the scorer. Stock-vLLM numbers are never compared with Modal numbers.
- **Spend.** $144.26 of $150 in credits, 22 jobs.

**Brev: trial sampling and trial dev evals.**
- Nebius-provider 1x H200 boxes running Halo's vLLM image (tensor parallel 1; `modal/brev_sample.sh`): debounce
  sampling, the rationalization runs, and the dev evals of two trials.
- **Spend.** About $97 of $100 in credits (estimate).

**Hugging Face Hub.**
- The public model was copied server-side from the private save repo and size-checked before going public.
- The dataset holds the SFT rows, the round-1 groups, every scored answer (pinned by sha256 in
  `results/answers/sources.json`) and the trial manifests and verdicts.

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
