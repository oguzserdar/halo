# TASKS: Halo Nemotron Verilog entry, free first part

Track: White Circle Halo, NVIDIA "Best Nemotron post-training". Submissions close 10 Dec 2026. Written 2 Dec 2026.

## Done looks like

- [x] A standalone local repo (no remote) that reproduces on a laptop with Python and Icarus Verilog only.
- [x] 24 original RTL tasks, split by circuit family, 16 train and 8 held out (`splits.json`); split rules tested.
- [x] `score.py` separates compile failure (0.0), compiles-but-wrong (0.05), partial (0.1 to 0.7), full pass (1.0) and
      infrastructure problems (unscored); extraction is deterministic and documented.
- [x] Planted controls pass on every task: 216 of 216 (`data/controls_table.txt`).
- [x] Builder writes Halo offline-GRPO rows; refuses references, held-out tasks and unflagged fixtures.
- [x] Fixture rows (hand-written, labelled) pass Halo's own renderer loaded from the pinned commit; 8 of 8 groups
      have mixed rewards. Halo's native loader and parser were NOT run.
- [x] Smoke, real and LoRA configs; every key resolved at 80c3e90.
- [x] Eval harness for base-vs-tuned pass@1, dry-run against a stub server.
- [x] COST.md, PUBLISH.md, PAID_STEP.md.
- [ ] Owner's yes on the paid calibration step (`PAID_STEP.md`).

Stays untouched: the Halo checkout (read only via `git show`), every private folder, any remote.

## Current base

Halo `80c3e90afa6b06f99f24c1d586ee2468d3548fd2`. Icarus Verilog 13.0. Python 3.14 standard library.

## Decisions ledger

| # | Decision | Why |
|---|---|---|
| 1 | Keep our own builder instead of `rejection_sample.py --output_format offline_grpo` | its reward is an in-process sequence-classification model; no simulator hook (HALO_NOTES.md) |
| 2 | One check per stimulus vector, with a constant-ceiling correction | 16-vector batches gave realistic buggy designs 0.05 (no partial credit); per-vector checks without correction gave constants up to 0.4 |
| 3 | Reward 0.05 for "compiles, no functional credit" | orders compiling above not compiling; small next to any functional credit |
| 4 | A simulator hang, crash or missing summary is rerun with the reference on the same bench: if the reference passes, the design caused it (`sim_fail`, 0.0); otherwise unscored | the brief: only failures not caused by the DUT are unscored. Each tool is retried once on a timeout because this host runs loaded |
| 5 | Candidates may not use system tasks (except `$signed`, `$unsigned`, `$clog2`), `force`/`release`/`deassign`, or `` `include`` | stops fake summaries and reading the expected vectors; comments are stripped first |
| 6 | Bench module name and output nonce randomised per run | a candidate cannot reference the bench or forge its lines |
| 7 | Full fine-tune is the primary real config; LoRA is the alternative | full FT is the measured Lightning offline GRPO path; LoRA is supported in code but unmeasured |
| 8 | `max_prompt_length` 1024 (upstream 512) | longest prompt 1,122 characters; left-truncation would cut the spec |
| 9 | Reasoning off by default (`enable_thinking: false`), same for base and tuned | cheaper; key name unverified, to be confirmed from the chat template |
| 10 | Store the assistant turn as returned, drop truncated answers | matches Halo's own sampler |
| 11 | Partial-credit control corrupts a fraction <= (1-c)/2 of vectors | a 50% corruption is below the constant ceiling on tasks with sparse outputs |
| 12 | Leak-scan patterns live in gitignored `.private/` | the list names private folders and must not be published |
| 13 | The builder drops tied groups (`--keep-tied` to keep); configs leave `drop_degenerate_groups` off | Halo raises when that option empties a split, and a one-group test split can be tied (`group_rows.py:110-127`) |
| 14 | A model completion that equals a reference is kept and flagged; a non-model one is an error | small canonical modules can be written identically by a model |
| 15 | Real configs save every 4 steps, keeping the newest; data and output paths are relative to this recipe checkout | a run that ends short still leaves a checkpoint (`script.py:307-310`); launch torchrun from this recipe checkout |
| 16 | Config values are checked too: `report_to: []` and no `save_strategy: steps` line | those are the forms upstream examples use; `report_to: none` and `eval_strategy: "no"` appear in none |
| 17 | Eval denominators are the requested N for both models | truncated or unscored samples must not shrink one model's denominator |

## Open items

1. Owner: is Lightning 30B-A3B the allowed checkpoint for the track (or must it be another Nemotron)?
2. Owner: GPU provider and credits; whole-node or per-GPU billing changes the cost by up to 4x (COST.md).
3. Owner: submission format and deadline time (time zone) for 10 Dec; what White Circle needs to rerun the recipe.
4. Owner: confirm shipping the Halo-derived configs under this repo's Apache-2.0 notice (PUBLISH.md).
5. Before the paid step: read Lightning's chat template for the reasoning switch key.
6. After calibration: 16 train tasks give 16 groups; a real run that should move held-out pass@1 likely needs more
   train tasks. Add tasks if calibration shows signal.
7. Unverified: exact vLLM flags for Lightning; real token counts and the real chat-template rendering (no tokenizer
   run; PAID_STEP.md renders them on the node); behaviour of transformers/TRL keys inside those libraries.
8. Watch in calibration: a correct design answered together with a testbench in one code block is `admission_fail`
   (the testbench uses system tasks).
