# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: opt-gpt-oss
- Model: openai/gpt-oss-20b
- Category (optimization tracks): data-processing
- Reference row (optimization tracks): gpt-oss-20b-data-processing-cpu16
- Best-use tracks: <!-- modal, baseten, nebius, openrouter, firecrawl, lovable, white-circle, or none -->
- Team lead: @oguzserdar
- Branch of the public fork that holds the final code: <!-- for example work -->

## What changed and why

<!-- Three to six sentences: what you changed, where in Halo, and why it is better. -->

## Result

Reference row `gpt-oss-20b-data-processing-cpu16`, CPU only: 16 map workers pinned to CPUs 0-15, the whole pinned
FineWeb-Edu sample cold per launch, 3 interleaved repeats per side, base `2e91de0e3aab`. Measured in the public
halo:hopper-1.3.0 image on a machine with one H100, which the row leaves idle.

- whole sample: 3,654.4 rows/s without the change, 7,658.7 rows/s with it (2.096x). The kit's four CPU checks
  (inputs, batch_digests, cold_launches, whole_launch) passed on every repeat.

## How to reproduce

```bash
# the one command from run.command in submission.yaml
```

<!-- GPUs it needs, the GPU type you measured on, and how many minutes it takes. -->

## What it builds on

The one-pass bake reuses four ideas published first by entries on other models, and is credited only for what it
adds on top (one pass with no intermediate dataset, dynamic batch tasks, the packed rows streamed in order):

- Batched tokenizer encoding: ickma2311 (https://github.com/ickma2311/halo/tree/opt-hf-data-processing,
  https://github.com/ickma2311/halo/tree/opt-hf-tokenization), kangyishuai
  (https://github.com/kangyishuai/halo/tree/codex/halo-opt-mistral-preprocessing,
  https://github.com/kangyishuai/halo/tree/codex/halo-opt-hf-qwen-tokenization), raunak2007
  (https://github.com/raunak2007/halo/tree/work), aymuos15 (https://github.com/aymuos15/halo/tree/opt-gemma-tok).
- Rejecting empty rows on Arrow data instead of a Python filter: aymuos15, ickma2311, aorfevre
  (https://github.com/aorfevre/halo/tree/work), brownzlee (https://github.com/brownzlee/halo/tree/work).
- Dropping rejected rows without a separate filter pass: kangyishuai, raunak2007, Anandb71
  (https://github.com/Anandb71/halo/tree/opt-inkling-cpu16).
- Forked workers that inherit the tokenizer instead of unpickling it: aymuos15.

## Limits

<!-- Where it does not help, what it costs, what you did not test. -->

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @oguzserdar, 2026-12-03
