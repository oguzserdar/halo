# Halo notes: what this repo relies on, with citations

All paths and line numbers are at Halo commit `80c3e90afa6b06f99f24c1d586ee2468d3548fd2` (origin/main on 2 Dec 2026),
read with `git show 80c3e90:<path>`. Nothing from Halo is copied into this repository; `validate_halo_rows.py` loads
one function from a local Halo clone at run time.

## Row contract

One JSONL line per prompt group: `prompt` (message list), `completions` (list of message lists), `rewards` (one
finite float per completion). Two lines with the same prompt are two groups.

- `agent-docs/training-methods/grpo/offline.md:12-24` (columns and example), `:26-27` (ties get zero advantage,
  length mismatch and non-finite rewards raise).
- `scripts/training/grpo/offline.py:41-53`: renders `prompt` and each completion through `render_prompt_completions`.
- `halo/data/pipeline/prompt_completion.py:13-32`: renders prompt + completion and strips the prompt prefix.
- `halo/trainers/grpo/offline/group_rows.py:36-44`: completions/rewards length check.
- `halo/trainers/grpo/objective/advantages.py:36-39` (quantile_norm, average ranks), `:76-84` (non-finite rewards
  raise), `:98` (clip to [-10, 10]).
- `halo/trainers/grpo/offline/group_rows.py:104-106,110-127`: with `drop_degenerate_groups`, each split (evaluation
  included) raises if no group survives. Our builder drops tied groups instead and the configs leave the option off.

## Can `rejection_sample.py --output_format offline_grpo` call our scorer as the reward?

**No.** Its reward is a sequence-classification reward model loaded in-process:

- `scripts/inference/reward_model/reward_model_arguments.py:33` makes `--rm_model_id` required ("The
  sequence-classification reward model").
- `halo/entrypoints/reward_scoring.py:86-87,103-114`: `boot_scoring_run` loads it with
  `AutoModelForSequenceClassification`; `halo/entrypoints/rejection_sampling.py:170-172` scores every hypothesis
  with that model. There is no hook for an external program.
- The other route, `scripts/before_training/score_offline_grpo.py`, prices completions with the reward terms of a
  YAML (`halo/entrypoints/offline_reward_scoring.py:25-37`), and the available sources are fixed:
  `accuracy`, `format`, `judge`, `reward_model`, `whitecircle` (`halo/rewards/graders/verifiable.py:84`). None runs
  a simulator.

So we keep our own path: `eval/sample_completions.py` samples from vLLM (OpenAI API), `score.py` simulates,
`build_offline_grpo.py` writes the rows. We copy the two behaviours of Halo's sampler that matter for data quality:
the assistant turn is stored as returned, extras included (`reward_scoring.py:123-138`), and an answer cut at
`max_tokens` is dropped (`rejection_sampling.py:47-52`).

## Config keys

`tests/check_config_keys.py` resolves every key of every file in `configs/` at the pin, and for keys whose value
picks a behaviour it also requires the exact `key: value` line in an upstream example (or a Halo `bool` field). Output
in `data/config_keys_check.txt`: 0 unresolved. Controls: `kl_beta` must resolve, a fake key must not,
`save_strategy: "no"` must be found, a fake value must not. The value check changed two lines: upstream writes
`report_to: []` (8 examples; `none` appears in none) and never writes `save_strategy: steps`.

- `advantage_method` and `kl_beta` are NOT obsolete after commit `4af663f` (the dapo change, an ancestor of
  80c3e90): both are live fields, `halo/configs/grpo_offline.py:48` and `:52`. The Lightning recipe just leaves them
  at their defaults (`quantile_norm`, `0.0`). `4af663f` retired `loss_type: bnpo` (`grpo_offline.py:25-30`).
- Keys from transformers' `TrainingArguments` and TRL's `ModelConfig` (`max_steps`, `save_strategy`, `use_peft`,
  `lora_r`, ...) are not defined in Halo (`halo/configs/script_arguments.py:105` subclasses TRL's `ModelConfig`), so
  the check accepts them when an upstream example at the same commit sets them. Their behaviour inside those
  libraries is unverified here (neither is installed).

## Does offline GRPO support `use_peft: true` on Lightning, with expert LoRA?

**Yes in code, not measured on Lightning.**

- `scripts/training/grpo/offline.py:89-96` calls `init_training_script` without `split_expert_lora`, so its default
  `True` applies (`halo/entrypoints/script.py:135`), and `script.py:160` peels `up_proj`/`down_proj` into native EP
  grouped expert-LoRA. `offline.py:137` then calls `configure_adapter_training` for the PEFT adapters.
- `halo/trainers/grpo/offline/reference.py:61-66,120-126`: the trainer has reference modes for PEFT (with native
  expert LoRA beside it) and for native expert LoRA alone. With `kl_beta: 0` (our configs) no reference model is
  needed at all (`reference.py:152-158`, `offline.py:56-81`).
- `agent-docs/training-methods/grpo/offline.md:7`: PEFT and expert LoRA are refused only under context parallelism,
  which we do not use. `:105-106`: PEFT and native expert-only LoRA reference scoring.
- `tests/gpu/trainers/lora/test_lora_offline_grpo.py:2-3,33`: an `expert_lora` mode for the offline trainer, run on
  small models.
- What is measured on Lightning: offline GRPO as a full fine-tune only (`agent-docs/models/nemotron-h.md:50,57`;
  the recipe sets `use_peft: false`, line 67). LoRA was measured on Lightning for SFT only
  (`examples/sft/nemotron_h/nemotron-3.5-lightning-ep8-lora.yaml:1-4`).
- For the tuned eval a LoRA run must fold its adapters into a servable checkpoint at save:
  `merge_expert_lora_on_save: true` (`halo/configs/parallelism_arguments.py:38-46`; the SFT recipe's lines 40-44).

Hence `configs/offline-grpo-lightning-verilog-real.yaml` is the full fine-tune (the measured path) and
`...-real-lora.yaml` is the unmeasured alternative.

## Lightning facts used for sizing

- 63 GB gathered weights (`nemotron-h.md:35`); one export ~59 GiB (`nemotron-h.md:44`, recipe line 47).
- Offline GRPO on 8x H200: 1,004 tok/s per rank, 42.0 GiB peak allocated, 44.5 GiB reserved on rank 0
  (`nemotron-h.md:57`; recipe lines 1-3). The 6.53 s step at `nemotron-h.md:47` is SFT and is not used.
- Upstream's own offline GRPO data: 1,201 of 1,400 GSM8K groups tied and carried no advantage
  (`nemotron-h.md:59`). This is why the calibration step has a go/no-go on mixed groups.
- Serving: vLLM 0.32.0 flags `--mamba-ssm-cache-dtype float32 --tensor-parallel-size 2 --reasoning-parser
  nemotron_v3` (`nemotron-h.md:198`; `human-docs/cookbooks/halo-nemotron-3.5-super-cookbook.md:141-150`). Those rows
  are Super VL's. `--trust-remote-code` there is needed for the vision config (`nemotron-h.md:198`), and Lightning
  has no `auto_map` (`nemotron-h.md:29`), so we drop it. That Lightning serves with exactly these flags is
  UNVERIFIED; `nemotron-h.md:48` says only that vLLM started an untrained Lightning export "with the cookbook's flags".
