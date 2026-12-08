# First paid step: calibration sample (needs the owner's yes)

**Population:** calibration (this step) and step F sample the GENERATED train pool, the items folder chip-gen
regenerates (`generate.py --split train --seed 1`, 600 items), never the 16 hand-written tasks: training uses the
generated families, so a calibration on the hand tasks says nothing about the rows. The command samples a slice of 16
pool items spread over the families (`--task-limit 16`), 8 answers each: 128 requests. `--max-requests 128` makes the
sampler refuse, before the first request, any command that would send more. Sampling uses `--max-tokens 16384`
(4,096 cut about 10% of answers).

**Ask:** about 1 GPU-hour on a 2-GPU node (H100/H200 class): 16 train prompts x 8 completions from the base
Lightning model, 128 requests at most. At $3.50 to $6.00 per GPU-hour that is roughly $3 to $5 by `cost_model.py`; budget up to 3 GPU-hours
($10 to $18) for setup trouble. If the provider only rents whole 8-GPU nodes, it is one node-hour.

**Why first:** Halo's own offline GRPO data for Lightning had 1,201 of 1,400 groups tied with no training signal
(`agent-docs/models/nemotron-h.md:59` at 80c3e90). If our tasks are all too easy or all too hard for Lightning, a
training run would learn nothing. The calibration sample tells us that for a few dollars, before any training spend.

## Steps

0. Before renting anything, on this machine: run the step 2 command with `--check-only` added. It refuses unless
   `data/isolation-report.json` passes for every registered set at their current digests and the plan fits
   `--max-requests 128`. Rent only after it passes. (With `chip/modal_sample.py` the launcher runs this check itself,
   and the worker repeats it before starting vLLM.)
1. Serve the base model with vLLM 0.32.0 (`eval/PLAN.md`, "Serving"). Read the model's chat template first and fix
   the reasoning switch (`--chat-template-kwargs`) for every later run.
2. `python3 eval/sample_completions.py --base-url <server> --model lightning-base --model-revision <hub revision> --tasks <generated train folder, seed 1> --task-limit 16 --n 8 --max-requests 128 --max-tokens 16384 --out data/calibration/completions.jsonl`
   (refused before the first request unless `data/isolation-report.json` passed for that folder at its current
   digest; one probe request goes first, then at most `--concurrency` in flight)
3. Copy the file home, shut the node down. Everything below runs on a laptop.
4. `python3 build_offline_grpo.py --tasks <generated train folder, seed 1> --completions data/calibration/completions.jsonl --model-revision <hub revision> --out data/calibration/lightning_offline_grpo.jsonl --manifest data/calibration/manifest.json`
   (reads `completions.jsonl.settings.json` beside it; writes only groups holding a full pass. Add `--partial-credit`
   to a second output to see the ablation's size.)
5. `python3 build_sft_rows.py --tasks <generated train folder, seed 1> --completions data/calibration/completions.jsonl --model-revision <hub revision> --out data/calibration/lightning_sft.jsonl --manifest data/calibration/sft_manifest.json`
6. `python3 validate_halo_rows.py data/calibration/lightning_offline_grpo.jsonl --halo-checkout <halo clone>`

Read the model's hub revision when the server starts and pass the same value to the sampler and to both builders;
the sampler records it in the settings, the builders refuse model completions without it or with another one, and
record it with the run seed in the manifest.

While the node is up (between steps 2 and 3), render a few calibration rows with the real Lightning tokenizer and
chat template, using the same `render_prompt_completions` call `offline.py:41-53` makes. That settles three things the
laptop could not: the ChatML stand-in in `validate_halo_rows.py`, the real prompt token count against
`max_prompt_length: 1024`, and how the template renders a stored `reasoning_content` or empty think block.

## Go / no-go (read from the manifest summary)

| Measure | Go if | Why |
|---|---|---|
| `groups_mixed_with_full_pass` | at least 8 of 16 | half the prompts must give a gradient toward a passing design; upstream's GSM8K data had 14% (199 of 1,400). Only these groups are written by default, so this is also the GRPO row count (`rows_written`) |
| `groups_distinct_accuracies` | at least 4 of 16 | groups where two designs that ran differ in checks passed, not only "compiles vs does not" |
| `slots.missing` | 0 | every requested slot is accounted for; a missing one is a request error to rerun |
| `completions_full_pass` | between 5% and 90% of the 128 | below 5%: too hard; above 90%: too easy, groups tie at 1.0 |
| Unscored + truncated | under 10% of the 128 | otherwise fix `max_tokens` or the infrastructure first |
| `admission_fail` | under 10% of the 128 | a correct design with a testbench in the same code block is rejected; if this is common, reword the prompt |

Passing the go threshold is enough for the smoke run, not for a real run: 8 mixed groups of 8 give about 1 optimizer
step per pass at 64 rows a step. On a go, the next ask is the smoke run on the same data (`configs/offline-grpo-lightning-verilog-smoke.yaml`, about
3 GPU-hours), which proves the scores reach Halo and a step trains. On a no-go, adjust the tasks (harder or easier
specs, more tasks) and resample; no training money has been spent.
