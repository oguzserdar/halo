# ft-nemotron chip entry: plan (approved by the owner 3 Dec; submit 9 Dec)

Track `ft-nemotron`, model `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`: about 31.6B parameters plus a 1.3B
multi-token head (agent-docs/models/nemotron-h.md). The guide's "under 30B" is advice, not a rule; Lightning is
eligible, is the smaller Nemotron Halo trains, and fits one 8-GPU node with LoRA (Super VL is larger, with vision). Task: write correct synthesizable Verilog from a spec, scored by simulation.
Branch `ft-nemotron-verilog`, cut from `work` (acknowledgment, Halo base `2e91de0e`).

## Done looks like

- A task generator that turns `(family, seed)` into a spec prompt, a Python golden model, a self-checking testbench
  and a reference design, and keeps only items whose reference passes the simulator and whose bench catches planted
  bugs. Running it with a new seed gives fresh items of the same kind.
- One `eval_command` that scores a model on the held-out set (pass@1 and compile rate, 3 seeds), runnable on the public
  Halo image.
- A general-ability check (instruction following, knowledge, math, tool use) run on the base model before any
  training, and on every candidate checkpoint after.
- Then, and only with the owner's yes and a cost: calibration sampling, training, evaluation.

Untouched: the speedup branch and the `public` remote.

## What exists (read 4 Dec)

`~/Documents/halo-nemotron-verilog` (local repo, no remote, Halo pinned at `80c3e90`):
- 24 hand-written tasks, 16 train and 8 held out, split by circuit family (`splits.json`). Each has `golden.py` (ports,
  stimulus, Python model), `spec.md`, `ref.v`; `gen_bench.py` derives `tb.v`, `vectors.hex`, `meta.json`.
- `score.py`: deterministic extraction, admission rules (no system tasks, no `force`, no `` `include``), randomised
  bench module name and nonce, rewards 0 (no compile) / 0.05 (compiles, nothing right) / 0.1-0.7 (partial) / 1.0 (pass),
  infrastructure failures unscored. Planted controls 216/216.
- `build_offline_grpo.py`, three Lightning configs (smoke, full, LoRA), `eval/` (pass@1 harness, dry-run only),
  `COST.md`, `PAID_STEP.md`. Nothing has run on a GPU.

What the rules add (RULES-FROM-GUIDE.md): the eval is rerun at 3 seeds; **fresh items come from our generator**;
check exact and near-duplicate overlap train vs eval; run a short **general check** (instruction following, knowledge,
math, tool use) where a clear drop costs points and a large drop disqualifies; read 100 random training rows; top 5
retrain from recipe and seed. Eval runs on the public image with internet downloads; a patch is fine if it needs no
restart. Score split: 35 result on our eval and fresh items, 20 usefulness, 20 data/evals, 25 writeup.

COMPETITORS.md: no Verilog, RTL or hardware entry in any public fork, issue, Space or Discord message (3 Dec). Nearest:
wrongnebula FiniteLoop (Z3-verified ARM64 code, ft-gpt-oss). Two ft-nemotron projects, both outside chip design.

## 1. Task generator

Move the 24-task machinery into the branch as `competition/verilog/` (it is ours) and add `generate.py`:

```
python3 generate.py --split eval --seed 1234 --n 100 --out items/fresh-1234   # a fresh draw of the same kind
```

**Families, not templates of one circuit.** Each family is a Python class with a parameter space, a spec writer, a
golden model, a stimulus plan and a reference RTL writer. About 14 families, each covering several of today's 24:

| Group | Families (parameters) | Covers today's |
|---|---|---|
| Bit logic | popcount (N), leading/trailing zeros (N, direction), parity tree (N, even/odd), gray encode/decode (N), one-hot/binary encode-decode (N, priority side) | popcount8, leading_zeros8, parity_tree16, gray_*, priority_encoder8, bin_to_thermo4 |
| Arithmetic | saturating add/sub (N, signed), abs diff (N), compare (N, signed, which flags), BCD increment (digits) | sat_add_u8, abs_diff8, signed_cmp8, bcd_increment2 |
| Datapath | barrel rotate/shift (N, direction, arithmetic), wide mux (ways, width), bit-field extract/insert (N, field) | barrel_rotate8, onehot_mux4x8 |
| Coding | Hamming encode/decode (code), CRC step (width, random polynomial), seven-segment (active level, glyph set) | hamming74_*, sevenseg_hex |
| Sequential | counters (modulus, up/down, enable, sync/async reset), clock dividers (ratio, duty), shift registers (SIPO/PISO, width), LFSR (width, random taps), FIFO flags (depth) | sat_counter4, tick_div5, sipo_shift8, lfsr8_step, fifo4_flags |
| Control | sequence detectors (random pattern, overlap, Moore/Mealy), debouncers (stable count), edge detectors (rise/fall/both), **random FSMs from a generated state table** | seq_detect1011, debounce4, edge_detector |

**Every item is checked before it is kept:**
1. The reference RTL passes its own bench in Icarus, 100% of checks.
2. The bench catches planted bugs: 6-10 mutants per item (bit flip in a constant, off-by-one, wrong reset value,
   swapped operands, inverted condition, dropped enable) must each fail at least one check; otherwise stimulus grows
   (exhaustive when inputs are 12 bits or fewer, else random plus corner cases) until they do, or the item is dropped.
3. A constant output and an always-zero design score under the existing ceiling.
4. The golden model and the reference agree on every vector (both already run; this is the cross-check).

**Specs read like an engineer wrote them**, from 3-5 phrasings per family with the port table, behaviour and one
worked example; no family name or parameter word that would let a model pattern-match the reference.

**Splits that survive the contamination check.** Held-out families (never generated for training), plus held-out
parameter regions of training families (for example widths 9-16 in eval when training uses 3-8). Item identity is a
hash of `(family, canonical params)`; train and eval sets share none, and specs are deduplicated by normalised text and
by a 5-gram near-duplicate check. The 24 hand-written tasks stay as a second,
human-written eval, so we also show gains outside the generator's own style.

**Seeds.** Train seeds, our eval seed and a reserved range for fresh draws are disjoint and written in the README, so a
fresh draw's `--seed` never reproduces a training item.

**Cost:** CPU only. Icarus on the laptop. Size: about 14 family files of 60-120 lines each, plus a shared driver.

**Icarus on the image (step D, 3 Dec, measured):** not in halo:hopper-1.3.0 (Ubuntu 24.04, Python 3.12.3). `apt-get
install iverilog` gives 12.0 in 11 s; building the pinned 13.0 from source takes 132 s. Both pass all 216 planted
controls and the bench check (`data/icarus-in-image/`). The eval command installs the apt 12.0 at run time.

## 2. General-ability check, before any training

Built and run on the **base model first**, so we know its numbers and noise before any checkpoint exists.

| Area | Set (public) | Items | Score |
|---|---|---|---|
| Instruction following | IFEval | 200 | strict prompt-level accuracy |
| General knowledge | MMLU-Pro | 300 (stratified by subject) | exact match on the option letter |
| Math | GSM8K test | 300 | exact match on the final number |
| Tool use | BFCL simple + multiple function calls | 200 | AST match of the call |

- Same serving as the task eval (vLLM, Lightning's chat template, reasoning setting fixed and identical for base and
  tuned), greedy plus 2 sampled seeds, so we know each score's spread.
- One command, `python -m verilog.general_check --model ... --seed ...`, results as JSON per area.
- **Gate, set from the base run's spread:** a checkpoint is a candidate only if no area drops by more than the larger of
  2 points and 2x the base's seed spread. A checkpoint that fails is not submitted.
- **Training choices that protect it:** LoRA first (the full fine-tune only if LoRA cannot move the eval); a small KL /
  reference term if the GRPO config supports it; mix 10-20% general replay rows if a drop appears; keep reasoning
  settings identical. Pick the checkpoint by the gate, not only by the Verilog score.

**Cost (needs your yes, numbers before running):** base check = 1,000 prompts on Lightning served on 2 GPUs. Estimate
about 0.5-1 GPU-hour once serving works, so roughly $3-7 on Modal H100 at $4.29/h per GPU; I will quote it exactly.

## 3. Order of work and spend

| Step | What | Spend |
|---|---|---|
| A | Port the 24 tasks into the branch; generator with 3 families end to end; checks 1-4 | none |
| B | All ~14 families; splits, dedupe, fresh-draw seed range; 500-item train pool, 150-item eval | none |
| C | General-check code, dry-run against a stub server (like the existing eval) | none |
| D | Icarus on the Halo image (CPU container) | cents, your yes |
| E | Base model: task eval + general check (2 GPUs) | ~$5-10, your yes |
| F | Calibration sample on the generator's train pool (PAID_STEP.md go/no-go) | ~$5, your yes |
| G | Smoke train (LoRA) then real run, gate checks, eval | quoted per run, your yes |

Steps A-C are next if you approve this plan. I will push the branch to origin (private) after your yes.

## Owner's answers (3 Dec)

1. Model: Lightning 30B-A3B.
2. Training: offline GRPO with the simulator reward, **LoRA**; SFT on passing answers is the fallback.
3. General check: IFEval, MMLU-Pro, GSM8K, BFCL.

D (Icarus on the image) runs now; E, F and G each wait for the owner's yes with a cost.

## Order

Each step starts as soon as the one before passes its gate; there is no calendar. The one fixed date is submission on
9 Dec. Before E or any spend: an Astra 6.2 xhigh review of this plan and the generator, and Fable 5.2's advice on the
training method and the general check, both shown to the owner.

## As built (step A, 4 Dec)

- `generate.py` with three families: `bitcount` and `satarith` (training families) and `seqdetect` (held out).
- **Split change from the plan:** `--split eval` holds held-out families only, so no eval item shares a family with
  training. Held-out parameter regions of training families are a separate split, `eval-params`, reported apart,
  because their specs differ from training specs mainly in numbers and a near-duplicate check would flag them.
- **Mutant threshold:** an item needs at least 5 planted bugs caught (the plan said 6-10 must each fail). A bug that
  survives an exhaustive bench, or a 3,000-4,000-vector second bench, is counted as equivalent to the reference (for
  example the overlap rule on a pattern that cannot overlap itself); one caught only by the bigger bench drops the item.
- Measured on the laptop: train seed 1 gives 53 distinct items (the space of these two families), all kept; eval seed 2,
  150 drawn, 148 kept (2 dropped for weak benches); same seed gives byte-identical items.

## As built (step B, 4 Dec)

- 17 families. Training (10): bitcount, satarith, prienc, shifter, compare, thermo, crcstep, lfsr, counter, shiftreg.
  Held out (7): seqdetect, randfsm, debounce, gray, hamming, zerocount, absdiff.
- Measured on the laptop: train seed 1, 600 drawn, 600 kept; eval seed 2, 200 drawn, 200 kept; eval-params seed 3,
  200 drawn, 200 kept.
- `overlap.py` (exact identity, exact normalised spec, word 5-gram Jaccard). Train vs eval: 0 identity and 0 spec
  matches, largest 5-gram similarity 0.19. Generated train vs the 8 hand-written held-out tasks: largest 0.17.
  **Train vs eval-params: 56 exact normalised-spec matches, 77 of 200 flagged at 0.5**, so eval-params is never a
  headline number; it would be contamination.
- Small parameter spaces cap some training families (thermo 9, bitcount 14, shifter 25, prienc 28 distinct items);
  the pool is dominated by crcstep, lfsr and compare unless sampling is reweighted.

## After Astra's review 1 (4 Dec)

- **Development set: debugging only (owner, 4 Dec).** The 99 items in `items/dev-seed3` come from the held-out
  families, the same families as the official 200, so they are used only to debug prompts and the eval command. No
  training decision (method, LoRA vs SFT fallback, kl_beta, replay, checkpoint) is made on them. Those decisions use
  a separate draw from the training families (owner, 4 Dec), never the official 200 or these 99. The recipe, the
  checkpoint rule and the decoding settings are frozen before the official eval's three seeds run, and nothing changes
  after.
- **Human eval:** the 8 hand-written held-out tasks only. The 16 hand-written training tasks are not evidence, and
  the generator's training families include their circuits (for example popcount8, sat_add_u8).
- **General gate (owner approved 4 Dec, replaces max(2 points, 2x spread)):** each run (greedy, s1, s2) compares base
  and candidate on the same items; a candidate passes only if no area drops by more than 2 points in any run; each drop
  is reported with a paired bootstrap 95% interval. In `eval/general_check.py gate`.
