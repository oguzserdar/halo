# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: opt-gpt-oss
- Model: openai/gpt-oss-20b
- Category (optimization tracks): data-processing
- Reference row (optimization tracks): gpt-oss-20b-data-processing-cpu16
- Best-use tracks: modal
- Team lead: @oguzserdar
- Branch of the public fork that holds the final code: opt-gpt-oss-fused-bake

## What changed and why

Halo bakes a raw-text dataset in two passes: one map tokenizes every row into a new dataset, and a second map packs
those token rows into fixed-length rows. This change does both in one pass. The new function is
`coordinated_tokenize_and_pack_texts` in `halo/data/pipeline/coordinated_map.py`, and
`halo/data/preprocessed/preparation.py` chooses it. Forked workers each take a 1,000-row batch of text, encode it with
the tokenizer's batched encoder, append EOS and pack it with the same TRL packer. The main process streams the packed
batches in order into one Arrow file, so no intermediate token dataset is written and read back.

The one-pass path runs only when it provably gives the same rows, a test made by `resolve_one_pass_pack_refusal` in
`halo/data/preprocessed/tokenization.py`. Truncation, a custom tokenizer, more than one rank or a non-fork start
method all keep the two passes, and Halo logs why.

## Result

Reference row `gpt-oss-20b-data-processing-cpu16`, CPU only: 16 map workers pinned to CPUs 0-15, the whole pinned
FineWeb-Edu sample cold per launch, 3 interleaved repeats per side, base `2e91de0e3aab`. Measured in the public
halo:hopper-1.3.0 image on a machine with one H100, which the row leaves idle.

- whole sample: 3,654.4 rows/s without the change, 7,658.7 rows/s with it (2.096x). The kit's four CPU checks
  (inputs, batch_digests, cold_launches, whole_launch) passed on every repeat.
- The full launch, from start to exit, went from 44.7 s to 29.9 s (medians, base and change).

The reported run is the median of three kit runs of the same commit, `69918a4c`, each on its own container with one
idle H100. The manifest holds its result block unchanged.

| run | base rows/s | change rows/s | gain |
|---|---|---|---|
| H100, first run (reported) | 3,654.4 | 7,658.7 | 2.10x |
| H100, repeat | 3,277.9 | 6,246.5 | 1.91x |
| H100, second repeat | 3,166.6 | 6,754.0 | 2.13x |

Range 1.91x to 2.13x; all four checks passed in every run. One more repeat landed on an H200, because Modal may serve
a plain H100 request with one; it gave 2.02x and is not counted. Two earlier runs on 24-CPU containers with no GPU gave
1.80x, with the checkout flagged as modified by the upload, and 1.94x from a clean clone. Every run's output is in
`competition/fused-bake/kit-results/`.

## Ablation

The credited tricks (batched encoding, rejecting rows on Arrow before the map, a fork-inherited tokenizer) were put
into Halo's old two-pass flow on a side branch, `ablation-two-pass-tricks` at `bd6a366c`, which is never merged. Two
kit runs, each 3 interleaved repeats per side on its own container with one idle H100, all four checks passing:

| comparison | base rows/s | change rows/s | gain |
|---|---|---|---|
| Halo base `2e91de0e` -> tricks in two passes `bd6a366c` | 3,123.4 | 5,010.0 | 1.60x |
| tricks in two passes `bd6a366c` -> one-pass fusion `69918a4c` | 3,076.1 | 3,735.9 | 1.21x |

So the one pass itself adds 1.21x over the same tricks run in two passes. Absolute rates differ between containers
(the second ran on a slower machine); each gain compares both sides on the same machine, interleaved. Results:
`competition/fused-bake/kit-results/2026-12-04-ablation-*`.

## Commits, for matching against logs

| commit | when (UTC) | what |
|---|---|---|
| `b6dcd51b` | 2026-12-03 20:17 | design note |
| `ef0ccd31` | 2026-12-03 21:02 | first code of the one-pass bake |
| `41aaa829` | 2026-12-03 22:59 | the code as first measured |
| `c486bc19` | 2026-12-04 03:16 | first kit measurement committed (1.80x) |
| `69918a4c` | 2026-12-04 04:18 | the head measured for the reported result |
| `bd6a366c` | 2026-12-04 06:27 | ablation arm, side branch only |

## How to reproduce

```bash
python scripts/benchmarks/reference/compare.py measure gpt-oss-20b-data-processing-cpu16
```

One GPU slot (the row runs on 16 pinned CPUs and leaves the GPU idle), measured on an H100 machine in
`public.ecr.aws/whitecircle/halo:hopper-1.3.0`; 2.2 minutes from a cold cache, downloads included. The base-vs-change
comparison above is the kit's own run and report, from a clean `git clone` of this branch:

```bash
python scripts/benchmarks/reference/compare.py run gpt-oss-20b-data-processing-cpu16 \
    --base 2e91de0e3aab1387d608845ecc3ec119c7924775 --repeats 3 --root /tmp/ref
python scripts/benchmarks/reference/compare.py report /tmp/ref/results/gpt-oss-20b-data-processing-cpu16
```

Its output is in `competition/fused-bake/kit-results/2026-12-03-modal-h100-idle/`. Row-for-row parity with the two
passes (Qwen3 and gpt-oss tokenizers, three packing strategies, 1 and 3 workers) is
`pytest tests/cpu/data/test_one_pass_text_pack.py`.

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

- It helps only a raw-text bake that packs and is eligible as above; every other dataset path is unchanged.
- One rank only: a multi-rank bake keeps the two passes. Not measured on any row but this one.
- The source parquet is still loaded into a dataset before the pass; streaming it straight from parquet is not done.

## Platforms used

- Modal: every in-image test and measurement ran on Modal, in CPU containers and in containers that held one idle
  H100. That covers the CPU test suite, the parity tests, every kit run listed above, the ablation and the cold `run.command` timing. The kit
  run reported above is the one on the idle-H100 machine. Total so far: $5.36 of Modal compute, the ablation and repeat runs included.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @oguzserdar, 2026-12-03
