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

This entry makes Halo tokenize and pack a raw-text dataset in one pass instead of two. On the reference row, on a B200
node, the base bakes 4,120.7 rows/s and the change bakes 7,720.2 rows/s, 1.87x.

Halo bakes a raw-text dataset in two passes. One map tokenizes every row into a new dataset, and a second map packs
those token rows into fixed-length rows. This change does both in one pass. `coordinated_tokenize_and_pack_texts` in
`halo/data/pipeline/coordinated_map.py` hands forked workers one 1,000-row batch at a time. Each worker encodes its
batch with the tokenizer's batched encoder, appends EOS and packs it with the same TRL packer. The main process
streams the packed batches in order into one Arrow file, so no intermediate token dataset is written and read back.

The one pass runs only where `resolve_one_pass_pack_refusal` in `halo/data/preprocessed/tokenization.py` finds no
reason its rows could differ from the two passes'. These are checks, not a proof. Every other case keeps the two
passes, and Halo logs why.

## Result

Reference row `gpt-oss-20b-data-processing-cpu16`, CPU only, measured by the kit on a B200 node with the GPU idle,
base `2e91de0e3aab`, head `8bd8d47e`, 3 interleaved repeats per side: 4,120.7 rows/s without the change and 7,720.2
rows/s with it, a gain of 1.87x. The four CPU checks (inputs, batch_digests, cold_launches, whole_launch) passed on
every repeat. The full launch went from 41.8 s to 30.6 s (medians). On 4 Dec, at `504b643a` on another B200 node, the
same comparison gave 6,061.3 and 11,450.8 rows/s, 1.88x. Absolute rates differ between nodes, and the gain held.

Every other run (H100 repeats, H200, CPU containers, the ablation, other models' rows) is in the writeup,
`competition/fused-bake/WRITEUP.md` (published at https://huggingface.co/spaces/oguzserdar/halo-fused-bake), with its output folder under
`competition/fused-bake/kit-results/`. The agent session logs are in https://huggingface.co/datasets/oguzserdar/halo-trajectories
(speedup-shared.tar.gz and speedup.tar.gz).

## How to reproduce

```bash
python scripts/benchmarks/reference/compare.py measure gpt-oss-20b-data-processing-cpu16
```

It takes one GPU slot, left idle, and ran in 1.14 minutes from a cold cache in a fresh B200 container in
`halo:blackwell-1.3.0`. The comparison is the kit's own `compare.py run ... --base 2e91de0e3aab1387d608845ecc3ec119c7924775 --repeats 3`, output in
`competition/fused-bake/kit-results/2026-12-07-b200-final/`. Parity with the two passes:
`pytest tests/cpu/data/test_one_pass_text_pack.py`.

## What it builds on

Batched encoding (ickma2311, kangyishuai, raunak2007, aymuos15), rejecting empty rows on Arrow data (aymuos15,
ickma2311, aorfevre, brownzlee), dropping rejected rows without a filter pass (kangyishuai, raunak2007, Anandb71) and
forked workers inheriting the tokenizer (aymuos15) came from other entries. Links are in `builds_on` and the writeup.
This entry adds the one pass with no intermediate dataset, dynamic batch tasks and the ordered writer.

## Limits

Only an eligible raw-text packed bake on one rank takes the one pass. A bake cut with `--test_size` keeps the two
passes. The full list is in the manifest's `limitations`.

## Platforms used

Modal: every in-image test and kit measurement, in CPU containers and in containers holding one idle H100, H200 or
B200. Modal billed $18.49 by 21:00 UTC on 7 Dec.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @oguzserdar, 2026-12-03
