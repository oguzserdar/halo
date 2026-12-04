# One-pass tokenize and pack for raw-text bakes

Team lead: @oguzserdar. Track opt-gpt-oss, reference row `gpt-oss-20b-data-processing-cpu16`, Halo base `2e91de0e3aab`,
branch `opt-gpt-oss-fused-bake`.

## Result

On `gpt-oss-20b-data-processing-cpu16`, measured by the kit on a B200 node with the GPU idle: 6,061.3 rows/s without
the change and 11,450.8 rows/s with it, a gain of 1.88x (1.8892), all four CPU checks passing on every repeat. Head
`504b643a`, base `2e91de0e3aab`, 3 interleaved repeats per side. The full launch went from 29.5 s to 21.2 s (medians).

Each launch of the row also spends less time preparing data: on an H100 kit run at `087f7290`, the head before the
review fixes, the full launch from start to exit went from 49.5 s to 36.5 s (medians), 13 s saved per launch.

Gains in this file are cut, never rounded up, to two decimals.

![Speedup of three kit runs](charts/speedup-kit-runs.png)

## What changed and why

Halo bakes a raw-text dataset in two passes: one map tokenizes every row into a new dataset, and a second map packs
those token rows into fixed-length rows. This change does both in one pass.
`coordinated_tokenize_and_pack_texts` in `halo/data/pipeline/coordinated_map.py` hands forked workers one 1,000-row
batch of text at a time. Each worker encodes the batch with the tokenizer's batched encoder, appends EOS and packs it
with the same TRL packer the two passes use. The main process streams the packed batches in order into one Arrow file,
so no intermediate token dataset is written and read back.

![The bake before and after](charts/pipeline-before-after.png)

The one pass runs only where `resolve_one_pass_pack_refusal` in `halo/data/preprocessed/tokenization.py` finds nothing
that could make its rows differ from the two passes'. Truncation, a tokenizer that changes its encode path (on its
class or on the instance), a sampling tokenizer, more than one rank, a non-fork start method, an index-mapped split and
a few more cases keep the two passes, and Halo logs why. Before trusting the batched encoder, the gate also encodes the
first 32 kept texts both ways and compares them. These are checks, not a proof: a tokenizer whose output depends on
text the probe does not see could still differ.

## Method

1. Batched encoding, rejecting empty rows on Arrow data before the map, and forked workers that inherit the tokenizer:
   ideas published first by other entries (see "What it builds on").
2. Added here: one pass per batch with no intermediate token dataset and no separate pack pool, dynamic batch tasks
   instead of contiguous shards, and the packed rows written in order by one writer. The output fingerprint is a
   digest of the packed rows, so an identical bake keeps the cache keys it feeds.
3. Tried and dropped: streaming the source parquet straight into the pass (0.19 s of a 36 s launch), and overlapping
   the tokenizer load with the dataset read (0.64x on a CPU A/B, so slower).

## All measurements

Every kit run is `compare.py run gpt-oss-20b-data-processing-cpu16 --base 2e91de0e... --repeats 3`, all four CPU checks
(inputs, batch_digests, cold_launches, whole_launch) passing on every repeat. Outputs are in
`competition/fused-bake/kit-results/`.

| run | head | base rows/s | change rows/s | gain |
|---|---|---|---|---|
| **B200, reported** | `504b643a` | 6,061.3 | 11,450.8 | **1.88x** |
| B200, before the review fixes | `087f7290` | 5,256.2 | 10,193.7 | 1.93x |
| H100, before the review fixes | `087f7290` | 3,699.0 | 6,958.5 | 1.88x |
| H100, first run | `69918a4c` | 3,654.4 | 7,658.7 | 2.09x |
| H100, repeat | `69918a4c` | 3,277.9 | 6,246.5 | 1.90x |
| H100, second repeat | `69918a4c` | 3,166.6 | 6,754.0 | 2.13x |
| H200 (Modal served a plain H100 request with one) | `69918a4c` | 3,503.9 | 7,091.7 | 2.02x |
| 24-CPU container, checkout flagged modified by the upload | `41aaa829` | 2,875.4 | 5,179.5 | 1.80x |
| 24-CPU container, clean clone | `41aaa829` | 3,025.4 | 5,874.4 | 1.94x |

Absolute rates differ between machines; each gain compares both sides on the same machine, interleaved. The cold
`run.command` took 1.1 minutes on the B200 node at `504b643a` and 6.2 minutes at `087f7290` on another B200 container;
the difference was not investigated.

**Other models' rows, same code** (H100, `087f7290`), as evidence that nothing is specific to gpt-oss:

| row | base rows/s | change rows/s | gain |
|---|---|---|---|
| `qwen3-4b-data-processing-cpu16` | 3,356.2 | 7,379.0 | 2.19x |
| `gemma4-26b-a4b-data-processing-cpu16` | 2,952.1 | 6,629.1 | 2.24x |

**Ablation** (H100, `69918a4c`). The credited tricks were put into Halo's old two-pass flow on a side branch,
`ablation-two-pass-tricks` at `bd6a366c`, never merged:

| comparison | base rows/s | change rows/s | gain |
|---|---|---|---|
| Halo base -> tricks in two passes `bd6a366c` | 3,123.4 | 5,010.0 | 1.60x |
| tricks in two passes `bd6a366c` -> one pass `69918a4c` | 3,076.1 | 3,735.9 | 1.21x |

The second line compares two branches that differ in more than the fusion alone (the one-pass branch also batches work
dynamically and writes in order), so it measures the one-pass design as a whole, not each part.

## Tests

In `halo:hopper-1.3.0` at `504b643a` (`image-tests/`): ruff clean on the whole repository; the data-pipeline suites
147 passed, 7 skipped (tokenizers those suites do not need here); the parity file 34 passed, none skipped, with both
tokenizers cached; `tests/cpu/conventions` fails the same 24 tests and errors the same 19 at the head as at the base
commit in the same container (host port range and `/proc` files the container lacks).

## Commits, for matching against logs

| commit | when (UTC) | what |
|---|---|---|
| `b6dcd51b` | 2026-12-03 20:17 | design note |
| `ef0ccd31` | 2026-12-03 21:02 | first code of the one-pass bake |
| `41aaa829` | 2026-12-03 22:59 | the code as first measured |
| `69918a4c` | 2026-12-04 04:18 | the head of the H100 runs |
| `bd6a366c` | 2026-12-04 06:27 | ablation arm, side branch only |
| `087f7290` | 2026-12-04 | head before the review fixes |
| `504b643a` | 2026-12-04 | review fixes; the head of the reported result |

## How to reproduce

In `public.ecr.aws/whitecircle/halo:blackwell-1.3.0` on a B200 machine, from a clean clone of this branch:

```bash
python scripts/benchmarks/reference/compare.py run gpt-oss-20b-data-processing-cpu16 \
    --base 2e91de0e3aab1387d608845ecc3ec119c7924775 --repeats 3 --root /tmp/ref
python scripts/benchmarks/reference/compare.py report /tmp/ref/results/gpt-oss-20b-data-processing-cpu16
```

Row-for-row parity with the two passes (Qwen3 and gpt-oss tokenizers, three packing strategies, 1 and 3 workers):
`pytest tests/cpu/data/test_one_pass_text_pack.py`, which needs both tokenizers in the local Hugging Face cache.

## Limits

- Only an eligible raw-text packed bake on one rank takes the one pass; every other path is unchanged.
- A bake cut with `--test_size` reads its splits through an index mapping, which the gate refuses, so it keeps the
  two passes.
- A worker that hangs (not one that dies) holds the bake until it is killed.
- Packed batches wait in memory between the workers and the writer; nothing was measured past 16 workers.
- The packed output carries a digest fingerprint, not Halo's usual map cache key.
- The source parquet is still loaded into a dataset before the pass.

## What it builds on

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

## Platforms used

- Modal: every in-image test and measurement ran on Modal: CPU containers for the test suites, A/B probes and chart
  rendering, and containers holding one idle H100, H200 or B200 for the kit runs, the ablation and the cold
  `run.command` timings. Billed total: $15.56 by 22:00 UTC on 4 Dec, the failed and repeated runs included.

## Agents

Claude Code with claude-opus-5-5 wrote the code and ran the measurements. Codex CLI with gpt-6.2-astra and Claude Code
with claude-fable-5-2 reviewed the code and the evidence; Fable also took the early component timings.
