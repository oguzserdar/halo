# Training-data side: GRPO pass-only and the SFT arm (branch chip-fix-train, from 0b63d4ba)

## Done looks like

- `build_offline_grpo.py` writes only groups holding a 1.0 by default; `--partial-credit` keeps the old behaviour as an
  ablation.
- `build_sft_rows.py` exports distinct simulator-passing answers from the same completions file, 2-4 per prompt,
  weighted toward rarely passed prompts, as Halo SFT rows; `configs/sft-lightning-verilog-lora.yaml` beside the GRPO
  LoRA config, same LoRA targets and EP layout.
- Both builders share one intake (`train_intake.py`): train-role sets and items only, known sources only, one record per
  sample slot, run seed / model / model revision / sampler settings in the manifest, requested slots reported with the
  missing ones.
- Calibration counts: distinct accuracies among designs that ran, every requested slot, prompts x completions, kept
  groups and rows, a sizing line (steps per pass, 2-3 passes, 6-8 saves); optional per-family row cap.
- Config comments: no dev-set decisions, no stale 16-prompt text, no 5% held back, outputs on external scratch,
  a one-step kl_beta 0.05 smoke.
- `sh run_all.sh` passes (also with HALO_CHECKOUT set to this worktree).

Untouched: score.py, eval/, gen_bench.py, generate.py, vgen/, splits.json, tasksets.py, items/, PLAN.md.

## Done looks like, round 2 (owner, 4 Dec, after the restart)

- SFT set = simulator-passing teacher answers (OpenRouter, one file per teacher model) plus the base's own passing
  answers. `train_intake.load_teacher` reads teacher files through an explicit teacher schema (origin "teacher" in
  the settings, provider, usage block, no token ids, no request seed); `load` (base) is unchanged and both refuse
  each other's files. Reasoning is stripped before scoring; the stripped text is the row.
- `build_sft_rows.py --completions <base> --teacher-completions <file> ...`: reward 1.0 only, dedupe across sources by
  normalised design, per-prompt cap from the base pass rate, rows per source and per family, every source model and
  provider in the manifest with `generated_with` lines "openrouter: <model>". GRPO refuses teacher files.
- Render gate: base rows strict vLLM ids as before; teacher rows by Halo render + Lightning re-tokenize round trip,
  routed on the manifest's origin. CPU tests with the fake tokenizer.
- SFT and GRPO LoRA configs default to ep2 on 2 GPUs (torchrun --nproc_per_node=2), ep8 named as upstream; 32 and 64
  rows a step kept (accumulation 16 and 32).
- README notes why Halo's teacher_distill path is not used.
- Untouched as before, plus operations.json.

## Decisions ledger

- Approved (owner via lead, 4 Dec): pass-only GRPO first; SFT as a real second arm; validation role name "val";
  checkpoint and kl_beta chosen on the val families.
- Mine: a prompt with one distinct passing design keeps that one row (no duplication). SFT config uses
  moe_balancing none (as the GRPO arm), packing off so steps per epoch are exact from the row count.
- test_size removed from the LoRA configs: with a list `dataset` and no test_size, Halo copies the first 100 train rows
  as a placeholder test split (halo/data/sources/corpus.py:226 at 2e91de0e), so no row is held back.

- Owner, 4 Dec (supersedes "two parallel arms"): SFT first, then GRPO from the SFT model. GRPO starts as a new run
  with model_name_or_path = the merged SFT checkpoint (halo/checkpoint/adapters.py:200-207, checkpoints.md:513-514
  at 2e91de0e), not by resuming the adapter. GRPO samples should come from the SFT model; rows from base samples are
  off-policy and must be reported as such. Sampling max_tokens 16384; configs sized for it.
- Owner: no gain target other than +5 to +15 points over the base is written anywhere.

- Owner, 4 Dec: teacher data allowed (stronger open-weight teacher over OpenRouter, chosen by a bake-off), as plain
  SFT rows, not Halo teacher_distill. Training node 2 x H200, ep2.
- Mine (round 2, owner has not seen): per prompt the fill order is round robin over sources in command-line order
  (base first, then teachers as given), each source's designs in file order, skipping a design already taken; the cap
  stays keep_for(base pass rate); a prompt with no base sample uses rate 0 (cap 4). Teacher records with a finish
  reason other than "stop", an unclosed think block, or empty text after stripping are dropped and counted.
  `generated_with` lists teachers that contributed a row; the base's own samples are listed separately.
- Teacher schema is my definition (no teacher sampler exists yet); asked the lead 4 Dec.

- Done round 2 (4 Dec): ce4ddedc intake + builder, 5a89820a gate, 9fc303dc configs ep2, README. Smoke and full
  fine-tune configs left on 8 GPUs (not asked; full fine-tune does not fit 2 GPUs).

- Owner via lead, 4 Dec: fill order, rate 0 without base samples, whitespace strip, drop-and-count all approved.
  generated_with also lists the base as "modal: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16" when a base row
  is kept. GRPO smoke at ep2 fine; full fine-tune stays on 8.

## Open

- Teacher schema accepted by the lead (4 Dec) with optional integer request_seed and reasoning_chars; the lead writes
  the OpenRouter sampler (chip/bakeoff.py) to it.
- Base sampler on chip-fix-score changed its settings and token-id fields; this intake is not yet checked against it.
- The real Lightning template (generation prompt prefill, whether it trims assistant text) is checked only by the
  gate in Halo's image.

- Real Lightning template render and loss boundary of the SFT rows (needs the tokenizer).
- Sampler does not record the model revision; the builders take `--model-revision`.
