# Verilog RTL post-training for Nemotron 3.5 Lightning on Halo

A small, self-contained recipe for post-training `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` to write
correct RTL from a spec, with White Circle's Halo trainers and rewards from the Icarus Verilog simulator.

What ran for the submission is LoRA SFT on the base model's own thinking traces. On Modal, the base model answered
the 600 generated training questions 4 times each with thinking on. The simulator kept the 1,491 answers that pass
every check, and Halo's SFT trainer trained on them whole, reasoning included, for one epoch on 2 x H200
(`configs/sft-lightning-verilog-lora-v3full.yaml`, run 20261205-193526-7ee1f3, checkpoint 158). Every GPU job ran on
Modal through the launchers in `modal/`, with Halo at base `2e91de0e` in the `hopper-1.3.0` image. The offline GRPO
path and the OpenRouter teacher path below are built and tested but were not used for the submission.

- 24 original RTL tasks (16 train, seven held out, one excluded from both; split by circuit operation), each with a
  spec prompt, a Python golden model, a generated self-checking testbench and a reference solution kept only for the
  oracle and the controls.
- `score.py`: one candidate answer in, one JSON verdict out. Compile failures, partial passes and full passes get
  different rewards; infrastructure problems are left unscored, never priced.
- `build_offline_grpo.py`: sampled completions in, Halo offline-GRPO rows out (one row per prompt group holding a
  full pass; `--partial-credit` is the ablation).
- `build_sft_rows.py`: the base's sampled completions and a stronger open-weight teacher's OpenRouter answers in,
  Halo SFT rows out (distinct simulator-passing answers, 2-4 per prompt, reasoning stripped).
- Configs for a smoke run and the two-step real run: LoRA SFT on the passing answers (base and teacher), then
  offline GRPO LoRA starting from the merged SFT checkpoint, both on 2 x H200 with expert parallel size 2; derived
  from Halo's Lightning LoRA SFT and offline GRPO recipes (ep8 on 8 GPUs upstream).
- An eval harness for base-vs-tuned pass@1 on the held-out tasks.

Status: the submitted SFT run, its training-trace sampling and every dev and val eval ran on Modal GPUs (see `modal/`).
The offline GRPO step has not run. `PAID_STEP.md` and `COST.md` are the pre-launch notes.

## Requirements

Scoring needs Python 3.10+ and Icarus Verilog **13.0** (`iverilog -g2012` and the matching `vvp`). On Linux x86-64
`score.py` runs the prebuilt copy bundled in `third_party/icarus` (built in `halo:hopper-1.3.0`; it also runs in
`halo:vllm-0.32.0`, see `data/icarus-in-image/`); `HALO_ICARUS=path` uses the tools on `PATH` instead. The submitted training ran on Halo at `2e91de0e` in
`public.ecr.aws/whitecircle/halo:hopper-1.3.0` (the configs were first written against `80c3e90`); the LoRA
configs (SFT, GRPO and the GRPO smoke) run on 2 x H200 (`torchrun --nproc_per_node=2`, `expert_parallel_size: 2`);
the full fine-tune config keeps one 8-GPU node. Run `torchrun` from this recipe's root so the configs resolve `data/`;
checkpoints, caches and logs go to an external scratch volume at `/scratch/halo-verilog/` (each config's header has
the launch line).
Use `"$HALO_CHECKOUT/scripts/training/grpo/offline.py"` as the training script and make the Halo package
available on the Python import path.

## Score a model

From the recipe root, this is the competition's `finetune.eval_command`. Set `MODEL` and `REVISION` (base:
`nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` at `a9904d24bcc1d289a1950fa9d2b978c47cf903b9`; trained:
`oguzserdar/nemotron-lightning-verilog-sft` at `5ea3102abfde411be53b4f60b0f454cea706cd61`) and `SEED` (1234, 2234 or 3234). It samples the 200
official items once each with the frozen settings in `eval/FROZEN_SETTINGS.json` (thinking on, temperature 1.0,
top_p 0.95, 32768 max tokens):

```sh
python3 -m eval.run_eval --model "$MODEL" --model-revision "$REVISION" --tasks items/eval-seed5 --seed "$SEED" \
  --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768 --max-requests 200 --used-for official
```

The submitted result: on the official set at seeds 1234, 2234 and 3234 the base passes 85, 87 and 86 tasks and the
trained model 92, 90 and 92. The dev set (213 tasks, `items/dev-0b63d4ba`, used to choose the model) and the val set
(100 tasks) were scored at the same settings with `--used-for debug`; `WRITEUP.md` has every number and
`results/rescore.py` recomputes them from the published answers in `results/answers`.

The reported runs sampled with `eval/sample_completions.py` in Modal sandboxes (`modal/modal_sample.py`, vLLM 0.32.0 on
2 x H100) at those settings, were scored by `eval/eval_pass1.py`, and `modal/ci4.py` gives the mean over seeds and the
paired bootstrap interval against the base.

The seven hand-written held-out tasks are scored the same way with `--tasks hand-heldout --max-requests 112`.
They are the only human-written eval. The 16 hand-written training tasks are never an eval.

This starts and stops a local vLLM server for Lightning. It requires the `vllm` CLI (recipe version 0.32.0)
and two suitable GPUs. For a model already served at an OpenAI-compatible endpoint, use its served name
and the server root URL. The scoring host then needs only the scoring tools above.

```sh
python3 -m eval.run_eval --base-url http://localhost:8000 --model lightning-base --model-revision "$REVISION" \
  --tasks items/eval-seed5 --seed 1234 --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768 \
  --max-requests 200 --used-for official
```

Run the same command for the base and trained model at each of three seeds, for example 1234, 2234 and 3234.
Each invocation requests one answer per task (`--n 1`). It prints pass@1, compiled and simulated counts per family, per task and
in total, out of the request count. `--max-requests` is required: a command that would send more requests is refused
before vLLM starts. Before any request the command checks two more things. The set needs a passing isolation report at
its current digest in `data/isolation-report.json`, hand sets included. A set of role `eval` also needs the frozen
settings in `eval/FROZEN_SETTINGS.json`.

`--seed` is the decoding seed only. Each request's seed is derived from the seed, the task id and the sample index by
a sha256 hash and stored in its record, so runs at different seeds share no request seed. A missing sample earns zero
for every metric. Each request is sent once. A failed request leaves its slot unanswered, and the command reports the
counts and exits nonzero. It does the same when a sample is unscored, which is a tool fault and not the model's. Such
a run is not a result. Answers are kept at `--out`, by default `data/eval/<set>-<model>-seed<seed>.jsonl`. Running the
same command again resumes and sends only the unanswered slots. Every request states top_k -1, min_p 0 and
repetition_penalty 1, so the server never fills them from the checkpoint's generation_config.json. Every run appends
one line to `eval/RUNS.jsonl`: time, command, model and revision, task set digest, seed, output, headline counts and
`--used-for` (debug, val or official).

The other paid commands take the same limit. `eval/sample_completions.py` draws training and calibration samples;
`--task-limit K` samples K tasks of a training set. `eval/general_check.py run` sends 3,960 requests for a full run and
refuses until `eval/general_selection.json` carries its digest.

To score fresh generated items, generate them with your own seed. Exclude by their saved manifests every identity of
our official eval `items/eval-seed5`, of both archived draws of commit 0b63d4ba in `items/retired-0b63d4ba`, and of the
development source `data/dev-source.manifest.jsonl`. generate.py also keeps out each excluded item's reset-polarity
twin. Without the archived manifests a seed-5 draw of 200 repeats 79 of their identities, and 84 of the first 220
planned with the replacement budget; both counted with `generate.plan`, no item built. The item seed and the decoding
seed are independent. `items/eval-seed5` must exist first: generate.py refuses a missing exclusion manifest. Each role
in `isolation_sets.json` holds exactly one set, so a fresh set gets its own registry: a copy with the fresh folder as
`official`, its count, seed and exclusions. Keep the folder outside `items/`, so the main report's scan of `items/`
stays clean, and give it its own report. The paid commands read the registry and items folder the report names:

```sh
python3 generate.py --split eval --seed 4321 --exclude-manifest items/eval-seed5/manifest.jsonl \
  --exclude-manifest items/retired-0b63d4ba/eval-seed2.manifest.jsonl \
  --exclude-manifest items/retired-0b63d4ba/dev-seed3.manifest.jsonl \
  --exclude-manifest data/dev-source.manifest.jsonl --n 100 --out fresh/fresh-4321
python3 - <<'PY'
import json
reg = json.load(open("isolation_sets.json"))
reg["active"]["official"] = [{"set": "fresh/fresh-4321", "count": 100, "seed": 4321, "exclude": [
    "items/eval-seed5/manifest.jsonl", *reg["historical"]["manifests"], "data/dev-source.manifest.jsonl"]}]
json.dump(reg, open("fresh/isolation_sets.json", "w"), indent=2)
PY
python3 isolation.py --sets fresh/isolation_sets.json --items fresh --report fresh/isolation-report.json
python3 -m eval.run_eval --tasks fresh/fresh-4321 --model "$MODEL" --model-revision "$REVISION" --seed "$SEED" \
  --isolation-report fresh/isolation-report.json --max-requests 1600 --used-for debug
```

`eval/eval_pass1.py` accepts sets of role `eval` (generated held-out families), `hand-heldout`, and `eval-params`
(training families at held-out sizes, a diagnostic, never a headline), and refuses training sets. It reloads the set
named in the run's settings, checks every file against its recorded sha256 and the set's digest against the one
recorded at sampling, and compares two runs only when they share that digest and the sampling settings.

## Isolation

`isolation.py` loads every set in `isolation_sets.json` together with the two archived manifests. The sets are the 600
training items, the 16 hand-written training tasks, the 200 official items, the seven hand-written held-out tasks, and
the validation and development sets. It fails if training shares an identity, an operation, a prompt text or a
function with anything held out, or if development or validation repeats an official or hand-held-out item. Functions
are compared by simulation, output bit by output bit, under every mapping of the inputs; a complement counts as a
match. The report lists every case each of these rules covers:

- The hand-written held-out `abs_diff8` keeps its `a_lt_b` output. It equals the less-than flag of an unsigned 8-bit
  comparator in the training data, or the complement of its greater-or-equal flag.
- Bit 0 of a Gray-to-binary decode is the parity of all its inputs, which equals bit 0 of a training ones-count. This
  one bit is accepted for the generated Gray decoders and the hand-written held-out `gray_decode6`, against
  `popcount8` and the generated bit counters.
- An output bit equal to one input bit, or to its inverse, on every input is a wire, not a function, and is not
  compared. The report counts the skipped bits per pair of sets. A bit that depends on two or more inputs is always
  compared.

Paid commands refuse a set without a passing report for its current digest (`isolation.verify_report`).

## Reproduce the local checks

```bash
./run_all.sh                      # set HALO_CHECKOUT=<halo clone at 80c3e90> to include the Halo checks
```

This regenerates and compares every testbench, runs the 216 planted controls, the unit tests, the fixture pipeline
and (with `HALO_CHECKOUT`) the config-key check and Halo's renderer on the fixture rows.

## Tasks and benches

Each `tasks/<id>/` holds `spec.md` (the prompt body), `golden.py` (ports, stimulus and the golden model), `ref.v`,
and the generated `tb.v`, `vectors.hex` and `meta.json`. `gen_bench.py --check` proves the generated files match.

Every stimulus vector is one check: a combinational input, or one clock cycle of a sequential design (inputs change on
the falling edge, the design updates on the rising edge, outputs are compared at the next falling edge). A check
passes only if every output matches exactly, so X or Z never passes. The bench prints one
`HALOCHK <nonce> <i> PASS|FAIL` line per check and one `HALOSUM <nonce> <passed> <total>` line. The nonce is random
per run, and the bench module gets a random name per run.

## Reward

| Verdict | Reward |
|---|---|
| no module found, forbidden construct, or compile/elaboration failure | 0.0 |
| compiled and ran, accuracy a <= c | 0.05 |
| compiled and ran, c < a < 1 | 0.1 + 0.6 (a - c) / (1 - c), strictly inside (0.1, 0.7) |
| every check passes | 1.0 |
| simulator hang, crash or malformed summary that the reference does not reproduce (the design caused it) | 0.0 |
| tool missing, compile timeout (after one retry), bench tampered, or a simulator failure the reference reproduces | unscored (null) |

`c` is the task's constant ceiling: the best accuracy any constant-output design can reach on its vectors (the
frequency of the most common expected output word). Without it, a design that ties a parity bit to 0 would earn half
credit. Halo's default advantage (`quantile_norm`) uses only the order of rewards in a group, so the mapping's job is
the order compile failure < compiles but wrong < partly right < right. The 0.3 gap below a full pass keeps "all checks
pass" dominant if a value-based advantage method is chosen instead.

## Extraction (deterministic)

1. Drop every `<think>...</think>` block; if a lone `</think>` remains, drop everything before it.
2. Among Markdown code fences, keep those containing `module <name>` as a whole word; the last one is the design.
3. Otherwise take the plain text from the first line starting with `module` (or a directive such as `` `timescale``,
   never a fence line) to the last `endmodule`, if the text names `module <name>`. This also recovers an unclosed fence.
4. Otherwise the verdict is `no_module` (reward 0.0).

Before compiling, comments and strings are stripped and the design is rejected (`admission_fail`, 0.0) if it calls any
system task other than `$signed`, `$unsigned` or `$clog2`, uses `force`, `release` or `deassign`, or uses `` `include``.
That stops a candidate from printing a fake summary or reading the expected vectors. Designs compile with
`iverilog -g2012`, and the prompt says so.

## Planted controls (`tests/run_controls.py`, full table in `data/controls_table.txt`)

On all 24 tasks: the reference scores 1.0; outputs tied to 0, tied to 1, or left undriven score 0.05 (never more);
a renamed port and a syntax error are compile failures (0.0); a design wrong on a fraction of vectors scores strictly
between 0 and 1; a correct answer wrapped in chatty Markdown with a decoy fence and a `<think>` block scores 1.0; a
correct design that also prints a fake summary is rejected. 216 of 216 controls pass.

## Training data rules

Both builders read through `train_intake.py`. `build_offline_grpo.py` and `build_sft_rows.py` accept only a training task set (`--tasks hand-train`, the default, or a `generate.py`
folder of split `train`), refuses a completion for a task in a held-out family or outside the set, takes each
prompt from the record's task directory and refuses it if that `spec.md` no longer matches the record's
`spec_sha256`, refuses any completion marked as a reference (and any
non-model completion whose extracted design matches a reference), flags a model completion that happens to equal a
reference, refuses fixture completions unless `--allow-fixture` is given, drops answers cut at `max_tokens`,
unscored answers and groups whose rewards all tie, and writes one row per task. They also refuse a source other than
`model:` or `fixture:`, a repeated sample slot, model completions without the sampler's settings file (task set
digest, thinking off, run seed checked against each request seed) or without `--model-revision`, and items whose own
folder is not a train split (`val`, `eval`, `dev` included). The manifest records the repo commit, the `iverilog`
version, the run seed, model and model revision, every requested slot (missing ones included) and the steps a pass. `fixtures/` holds
hand-written stand-ins used only to test this pipeline; `fixtures/FIXTURE_offline_grpo.jsonl` is not training data.

### Teacher answers (SFT only)

Not used for the submission: the submitted rows are base-model output only. The Kimi-K3.1-Pro teacher rows of the
v2 and v4 ablations were sampled on Nebius Token Factory with `modal/nebius_bakeoff.py`, not over OpenRouter.

The SFT set also takes simulator-checked answers from a stronger open-weight teacher sampled over OpenRouter (the
teacher is chosen by a bake-off; candidates nvidia/nemotron-3.5-super-vl, nvidia/nemotron-3-ultra-550b-a55b,
qwen/qwen3-coder-next, deepseek/deepseek-v4.1-flash). One file per teacher, each with its settings file, read by
`train_intake.load_teacher` through its own schema (see its docstring): settings with `"origin": "teacher"`,
`"api": "openrouter"`, the model id, task set digest, prompt version, tasks and `n`; records with
`source: "model:<openrouter id>"`, `sample_index`, `provider` and the OpenRouter `usage` block, optional integer
`request_seed` (recorded, not checked) and `reasoning_chars`, and no token ids. The base
checks are not loosened: the base loader refuses teacher settings (so GRPO never reads a teacher file) and the
teacher loader refuses records with token ids. Reasoning fields and
`<think>` blocks are stripped and only the final answer is scored and trained, since rows train thinking-off.
Only answers scoring 1.0 enter, deduplicated with the base's answers by normalised design, under the per-prompt cap
set by the base pass rate:

    python3 build_sft_rows.py --tasks <train items folder> \
      --completions data/train/completions.jsonl --model-revision <hub revision> \
      --teacher-completions data/train/teacher_<model>.jsonl [--teacher-completions <second teacher>] \
      --max-family-share 0.2 --out data/train/lightning_sft.jsonl --manifest data/train/sft_manifest.json

The manifest lists rows per source, provider and family, and `generated_with` lines for
`finetune.generated_with`: `modal: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` when a base row is kept, and
`openrouter: <model>` for each teacher that contributed a row. Teacher rows are plain SFT rows, not Halo's `teacher_distill` path: that trainer loads
the full frozen teacher on every rank beside the student and refuses a teacher whose tokenizer differs from the
student's (`agent-docs/training-methods/distillation/teacher-distillation.md`), and a teacher such as Super-VL is
about 241 GB in bf16. The token-render gate checks teacher rows by rendering with Halo and re-tokenizing the answer
with the Lightning tokenizer (round trip exact, loss from the first answer token); base rows keep the strict
comparison with vLLM's token ids.

## Files

| Path | Purpose |
|---|---|
| `gen_bench.py`, `benchlib.py` | testbench and vector generation |
| `score.py` | the scorer (`score.py <task id or item dir> <answer>`) |
| `tasksets.py` | task sets (hand-train, hand-heldout or a `generate.py` folder), verified against their sha256 |
| `isolation.py`, `isolation_sets.json` | every active set and archived manifest checked together: an active verdict (training, dev and val against evaluation; the exit status) and a historical one (archive exposure, recorded only); `verify_report` ties a passing report to a set's digest |
| `funcdedupe.py`, `overlap.py` | functional (simulated, output bits included) and text overlap between sets |
| `generate.py`, `vgen/` | generated, simulator-checked task items |
| `prompts.py` | the one prompt builder used by sampling, training rows and eval |
| `train_intake.py` | the guards and scoring both row builders share |
| `build_offline_grpo.py` | Halo offline-GRPO row builder |
| `build_sft_rows.py` | Halo SFT row builder (training step 1) |
| `check_render_tokens.py`, `render_gate.py` | the gate before training: Halo's trained tokens equal vLLM's sampled tokens for base rows, teacher rows survive the render / re-tokenize round trip (runs in Halo's image) |
| `validate_halo_rows.py` | row checks with Halo's own renderer loaded from a local clone |
| `eval/` | sampler, pass@1 evaluator, eval plan |
| `configs/` | smoke, real (full fine-tune), real GRPO LoRA and SFT LoRA configs |
| `tests/` | controls, unit tests, config-key check, leak scan |
| `HALO_NOTES.md`, `COST.md`, `PAID_STEP.md`, `PUBLISH.md` | notes, estimate, pre-launch step, release list |
| `WRITEUP.md`, `results/`, `charts/` | the writeup, the published answers with `rescore.py`, and the charts |
| `modal/` | the Modal and Nebius launchers that ran every paid job, the plans they ran and their tests (see "Modal launchers") |

## Modal launchers

`modal/` holds the code that ran every paid job, copied from the working folder it ran in. The launchers need the
`modal` client (set `MODAL_CLI` if it is not on `PATH`), a budget ledger named by `HALO_BUDGET_LEDGER` and, for
sampling, `HALO_RUNS_LOG`; each refuses to rent anything until the isolation report passes and its dollar cap fits
the ledger. Outputs land in `modal/G-results/` and `modal/sample-results/`, and the Nebius scripts write to `NEBIUS_OUT` (default
`nebius/` in the calling directory); git ignores all three inside `modal/`.

| File | What it does |
|---|---|
| `modal_G.py` | training: one Modal container on `G_GPUS` H200s in Halo's `hopper-1.3.0` image runs a plan's steps in order (the render gate, then `torchrun scripts/training/sft.py`), stops a step past the memory guard and downloads the delivered adapters and `report.json` |
| `make_sft_plan.py` | writes `modal_G`'s plan for an SFT run (v1, v2, v3, v4, v3full, v3gptoss) from the row builder's manifest, with its cap bound to the rows' sha256 and quote |
| `modal_sample.py`, `sample_job.py` | sampling: a Modal sandbox on 2 x H100 in Halo's `vllm-0.32.0` image serves one model and runs each plan step through `eval/sample_completions.py` |
| `make_eval_plan.py` | writes the dev and val eval plans for the base or an SFT checkpoint (seeds 1234, 2234, 3234; the 32k thinking-on settings) |
| `make_f_plan.py` | writes the training-trace sampling plans (step F), sharded, with the pilot and its complement |
| `eval_pair.py`, `sft-evals.sh` | launch several sampling plans in parallel under one ledger reservation; `sft-evals.sh` evaluates every checkpoint an SFT run delivered |
| `budget_ledger.py`, `eval_budget.py`, `ledger_hold.py`, `sft_quote.py` | the dollar ledger: SFT quotes, reservations and claims, what fits after a run from Modal's billing report, and holds at a finished run's upper bound |
| `paid_preflight.py` | the checks before anything bills: isolation, the sampler's own gate, committed files, new destinations |
| `memguard.py` | runs a local command and kills its process tree past a memory, time or disk limit |
| `bakeoff.py`, `nebius_bakeoff.py`, `teacher_quote.py`, `teacher-run.sh`, `teacher-thinking-probe.sh` | teacher sampling and quotes over OpenRouter or Nebius Token Factory (the bake-off and the Kimi runs); not used for the submitted rows |
| `ci4.py` | pass@1 over several seeds and the paired bootstrap 95% interval against a reference run |
| `*.json`, `plans/` | the plans the runs used (the tests read the top-level ones); `budget-ledger-2026-12-05.json` is the settled spend ledger |
| `test_launchers.py`, `test_bakeoff.py`, `test_eval_budget.py`, `test_nebius_lightning.py` | `VERILOG_DIR="$(cd .. && pwd)" python3 -m unittest test_launchers test_bakeoff test_eval_budget test_nebius_lightning`, run from `modal/` (VERILOG_DIR must be absolute), with fakes for Modal and the HTTP APIs |

## Licence

Apache-2.0, as Halo (`APACHE-2.0.txt` at the repository root). The configs are derived from Halo's example recipe, whose licence is Apache-2.0 with White
Circle's Supplemental Terms; see `PUBLISH.md`.
