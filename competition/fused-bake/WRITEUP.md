# One-pass tokenize and pack for raw-text bakes

**One-pass bake: 1.87x over Halo base, full launch 41.8 s to 30.6 s.**

On the reference row, on a B200 node, Halo's base bakes 4,120.7 rows/s and this change bakes 7,720.2 rows/s (3
interleaved repeats per side; launch times are medians). Halo tokenizes and packs a raw-text dataset in one pass
instead of two, with the same TRL packer.

The change is small: 3 source files in `halo/` (+428/−4), one docs page (+30/−1) and a 646-line CPU test
(`git diff --numstat 2e91de0e HEAD -- . ':!competition'`).

Team lead: @oguzserdar. Track opt-gpt-oss, reference row `gpt-oss-20b-data-processing-cpu16`, Halo base `2e91de0e3aab`,
branch `opt-gpt-oss-fused-bake`.

## Result

On `gpt-oss-20b-data-processing-cpu16`, measured by the kit on a B200 node with the GPU idle: 4,120.7 rows/s without
the change and 7,720.2 rows/s with it, a gain of 1.87x (1.8735), all four CPU checks passing on every repeat. Head
`8bd8d47e`, base `2e91de0e3aab`, 3 interleaved repeats per side. The full launch went from 41.8 s to 30.6 s (medians),
11.2 s saved per launch.

The same comparison on 4 Dec, at `504b643a` on another B200 node, gave 6,061.3 and 11,450.8 rows/s, 1.88x (1.8892).
That node ran both sides 1.47 to 1.48 times faster in absolute terms. The gain moved by 0.8%, well inside either run's
noise margin (7.1% and 5.2%). The code also changed between the two heads (the final review's fixes), so the 0.8% is
not split between node and code.

Gains in this file are cut, never rounded up, to two decimals.

![Speedup of three kit runs](charts/speedup-kit-runs.png)

## What changed and why

Halo bakes a raw-text dataset in two passes. One map tokenizes every row into a new dataset, and a second map packs
those token rows into fixed-length rows. This change does both in one pass.
`coordinated_tokenize_and_pack_texts` in `halo/data/pipeline/coordinated_map.py` hands forked workers one 1,000-row
batch of text at a time. Each worker encodes the batch with the tokenizer's batched encoder, appends EOS and packs it
with the same TRL packer the two passes use. The main process streams the packed batches in order into one Arrow file,
so no intermediate token dataset is written and read back.

![The bake before and after](charts/pipeline-before-after.png)

The one pass runs only where `resolve_one_pass_pack_refusal` in `halo/data/preprocessed/tokenization.py` finds nothing
that could make its rows differ from the two passes'. Truncation, a tokenizer that changes its encode path (on its
class or on the instance, an input-mode hook included), a backend that is not the tokenizers library's own, a sampling
tokenizer, more than one rank, a non-fork start method (the stdlib's or `datasets`'), an index-mapped split and a few
more cases keep the two passes, and Halo logs why. Before it trusts the batched encoder, the gate also encodes the
first 32 kept texts both ways and compares them. These are checks, not a proof: a tokenizer whose output depends on
text the probe does not see could still differ.

## Method

1. Batched encoding, rejecting empty rows on Arrow data before the map, and forked workers that inherit the tokenizer.
   Other entries published these ideas first (see "What it builds on").
2. What this entry adds: one pass per batch with no intermediate token dataset and no separate pack pool, dynamic batch tasks
   instead of contiguous shards, and the packed rows written in order by one writer. The output's fingerprint and Halo cache
   key are a digest of the packed rows, so an identical bake keeps the cache keys it feeds.
3. Tried and dropped:
   - Streaming the source parquet into the pass. Only the load was measured: Halo's loader against an eager pyarrow
     read of the same sample, medians 1.283 s and 1.098 s (5 alternating repeats each), a 0.185 s difference. That
     does not bound what a streaming bake would save, since no streaming bake was built or measured. The idea was
     dropped on this load-time evidence alone. Evidence: `evidence/stream-load-probe/`.
   - Overlapping the tokenizer load with the dataset read: a full kit comparison in a CPU-only container (24 usable CPUs in the kit's recording, 16 pinned) measured
     8,076.2 -> 5,229.3 rows/s, 0.64x (base `087f7290`, head `38bda9a9`, side branch, not in the public fork). The overlap made the bake slower. Evidence:
     `kit-results/2026-12-04-ab-overlap-slowdown/`.

## All measurements

Every kit run is `compare.py run <row> --repeats 3` on the row its table names, base `2e91de0e` unless the table says
otherwise, all four CPU checks (inputs, batch_digests, cold_launches, whole_launch) passing on every repeat. Each
run's `report.txt`, recordings and logs are in `competition/fused-bake/kit-results/`, its folder named in the
tables below.

Pinned inputs (`scripts/benchmarks/reference/rows.yaml`): the sample is `HuggingFaceFW/fineweb-edu`, config
`sample-10BT`, revision `87f09149ef4734204d70ed1d046ddc9ca3f2b8f9`, file `sample/10BT/000_00000.parquet`, 100,000
rows. Tokenizers: `openai/gpt-oss-20b` at `6cee5e81ee83917806bbde320786a8fb61efebee`, and for the other two rows
`Qwen/Qwen3-4B-Instruct-2507` at `cdbee75f17c01a7cc42f958dc650907174af0554` and `google/gemma-4-26B-A4B-it` at
`4d7ae4984b7db7de8f8457170b3f1a419ee76d52`.

| run | head | base rows/s | change rows/s | gain | folder |
|---|---|---|---|---|---|
| **B200, reported** | `8bd8d47e` | 4,120.7 | 7,720.2 | **1.87x** | `2026-12-07-b200-final` |
| B200, before the final review's fixes | `504b643a` | 6,061.3 | 11,450.8 | 1.88x | `2026-12-04-b200-final` |
| B200, before the first review fixes | `087f7290` | 5,256.2 | 10,193.7 | 1.93x | `2026-12-04-b200-087f7290` |
| H100, before the first review fixes | `087f7290` | 3,699.0 | 6,958.5 | 1.88x | `2026-12-04-h100-087f7290` |
| H100, first run | `69918a4c` | 3,654.4 | 7,658.7 | 2.09x | `2026-12-03-modal-h100-idle` |
| H100, repeat | `69918a4c` | 3,277.9 | 6,246.5 | 1.90x | `2026-12-04-modal-h100-repeat` |
| H100, second repeat | `69918a4c` | 3,166.6 | 6,754.0 | 2.13x | `2026-12-04-modal-h100-repeat-2` |
| H200 (Modal served a plain H100 request with one) | `69918a4c` | 3,503.9 | 7,091.7 | 2.02x | `2026-12-04-modal-h200-repeat` |
| CPU-only container, checkout flagged modified by the upload | `41aaa829` | 2,875.4 | 5,179.5 | 1.80x | `2026-12-03-modal-24cpu` |
| CPU-only container, clean clone | `c486bc19` (same code as `41aaa829`) | 3,025.4 | 5,874.4 | 1.94x | `2026-12-03-modal-clean-clone` |

Absolute rates differ between machines. Each gain compares both sides on the same machine, interleaved. The cold
`run.command`, one launch with its downloads, took 1.14 minutes at `8bd8d47e` and 1.22 minutes at the base, each in
its own fresh B200 container on 7 Dec (`2026-12-07-b200-final-cold-head`, `-cold-base`, identical batch digests).
Earlier: 1.09 minutes on the B200 node at `504b643a`, 6.2 minutes at `087f7290` on another B200 container and 2.20
minutes on the idle H100 machine at `4652f1d4`. Those differences were not investigated.

**Other models' rows** (H100, `087f7290`, the head before the first review fixes; the final code was measured on the
gpt-oss row only):

| row | base rows/s | change rows/s | gain | folder |
|---|---|---|---|---|
| `qwen3-4b-data-processing-cpu16` | 3,356.2 | 7,379.0 | 2.19x | `2026-12-04-qwen3-4b-087f7290` |
| `gemma4-26b-a4b-data-processing-cpu16` | 2,952.1 | 6,629.1 | 2.24x | `2026-12-04-gemma4-26b-087f7290` |

**Ablation** (H100, `69918a4c`). The credited tricks were put into Halo's old two-pass flow on a side branch,
`ablation-two-pass-tricks` at `bd6a366c`, never merged (side branch, not in the public fork):

| comparison | base rows/s | change rows/s | gain | folder |
|---|---|---|---|---|
| Halo base -> tricks in two passes `bd6a366c` | 3,123.4 | 5,010.0 | 1.60x | `2026-12-04-ablation-tricks-two-pass` |
| tricks in two passes `bd6a366c` -> one pass `69918a4c` | 3,076.1 | 3,735.9 | 1.21x | `2026-12-04-ablation-fusion` |

The second line compares two branches that differ in more than the fusion alone (the one-pass branch also batches work
dynamically and writes in order), so it measures the one-pass design as a whole, not each part. The two ablation runs ran in different H100
containers (the GPU UUIDs in their gpu.txt differ), so compare gains within a run, not rates across runs.

## Tests

In `halo:hopper-1.3.0` at `8bd8d47e` (`image-tests/2026-12-07-8bd8d47e-ruff-conventions-data-parity.txt`), ruff is
clean on the whole repository. The data-pipeline suites had 162 passed and 7 skipped (tokenizers those suites do not
need here). The one-pass file had 49 passed and none skipped, with both tokenizers cached. `tests/cpu/conventions`
fails the same 24 tests and errors the same 19 at the head as at the base commit in the same container (host port
range and `/proc` files the container lacks). Modal preempted the container once and reran the job from the start,
and the log shows both starts. The run before it, at `a4372404`, failed one test on a test-only bug (filelock's
acquire proxy has no `release()`), fixed in `8bd8d47e` (`image-tests/2026-12-07-a4372404-one-test-failed.txt`). The same suites at `504b643a` are in
`image-tests/` too.

## Commits, for matching against logs

| commit | when (UTC) | what |
|---|---|---|
| `b6dcd51b` | 2026-12-03 20:17 | design note |
| `ef0ccd31` | 2026-12-03 21:02 | first code of the one-pass bake |
| `41aaa829` | 2026-12-03 22:59 | the code as first measured |
| `69918a4c` | 2026-12-04 04:18 | the head of the H100 runs |
| `bd6a366c` | 2026-12-04 06:27 | ablation arm, side branch only |
| `087f7290` | 2026-12-04 | head before the first review fixes |
| `504b643a` | 2026-12-04 | first review fixes; the head of the 4 Dec B200 result |
| `4b3f33ad` | 2026-12-07 10:59 | the final review's fixes |
| `a4372404` | 2026-12-07 11:11 | tests on the three-argument gate, padding/truncation hook refused, stream closed on a failed write |
| `8bd8d47e` | 2026-12-07 11:53 | test fix (lock probe); the head of the reported result |

## How to reproduce

In `public.ecr.aws/whitecircle/halo:blackwell-1.3.0` on a B200 machine, from a clean clone of this branch:

```bash
python scripts/benchmarks/reference/compare.py run gpt-oss-20b-data-processing-cpu16 \
    --base 2e91de0e3aab1387d608845ecc3ec119c7924775 --repeats 3 --root /tmp/ref
python scripts/benchmarks/reference/compare.py report /tmp/ref/results/gpt-oss-20b-data-processing-cpu16
```

Row-for-row parity with the two passes (`Qwen/Qwen3-0.6B` and `openai/gpt-oss-20b` tokenizers, three packing strategies, 1 and 3 workers):
`pytest tests/cpu/data/test_one_pass_text_pack.py`, which needs both tokenizers in the local Hugging Face cache.

## Limits

- Only an eligible raw-text packed bake on one rank takes the one pass. Every other path is unchanged.
- A bake cut with `--test_size` reads its splits through an index mapping, which the gate refuses, so it keeps the
  two passes.
- A worker that hangs while every other batch succeeds holds the bake until it is killed. A failure anywhere ends all
  of the bake's workers.
- Memory: the main process holds the positions of every kept row of the split (and, for a text column with nulls, a
  split-wide mask array), each worker holds up to 1,000 whole encodings before packing, and packed batches wait in
  memory between the workers and the writer. Nothing was measured past 16 workers or past the 100,000-row sample.
- The eligibility probe compares 32 texts. It is a check, not a proof, and only the backend implementations the gate
  names are admitted.
- The parity tests need the `Qwen/Qwen3-0.6B` and `openai/gpt-oss-20b` tokenizers in the local Hugging Face cache. There is no offline
  tokenizer fixture.
- `coordinated_map.py` now holds the one pass's encoding, digest, pool and writer beside the existing coordinated
  maps. The code was not split into its own module.
- The source parquet is still loaded into a dataset before the pass.

## What it builds on

- Batched tokenizer encoding: ickma2311 (https://github.com/ickma2311/halo/tree/opt-hf-data-processing,
  https://github.com/ickma2311/halo/tree/opt-hf-tokenization), kangyishuai
  (https://github.com/kangyishuai/halo/tree/codex/halo-opt-mistral-preprocessing,
  https://github.com/kangyishuai/halo/tree/codex/halo-opt-hf-qwen-tokenization; both branches were linked on 4 Dec and
  are no longer on that fork), raunak2007
  (https://github.com/raunak2007/halo/tree/work), aymuos15 (https://github.com/aymuos15/halo/tree/opt-gemma-tok).
- Rejecting empty rows on Arrow data instead of a Python filter: aymuos15, ickma2311, aorfevre
  (https://github.com/aorfevre/halo/tree/work), brownzlee (https://github.com/brownzlee/halo/tree/work).
- Dropping rejected rows without a separate filter pass: kangyishuai, raunak2007, Anandb71
  (https://github.com/Anandb71/halo/tree/opt-inkling-cpu16).
- Forked workers that inherit the tokenizer instead of unpickling it: aymuos15.

## Platforms used

- Modal: every in-image test and measurement ran on Modal, because the kit needs Linux with 16 usable CPUs and the
  Halo image, which the Mac cannot run. The runner as it stood for the 7 Dec runs is in `evidence/modal-runner/` (see its NOTE.txt). That covers CPU-only containers for the test suites, two
  kit runs, the overlap A/B, the load probe and the 4 Dec chart rendering, and containers
  holding one idle H100, H200 or B200 for the other kit runs, the ablation and the cold `run.command` timings. Modal
  billed $18.49 in total by 21:00 UTC on 7 Dec, the failed, preempted and repeated runs included (read from Modal's billing
  export, not committed). Of that, $16.01 was
  billed by 4 Dec (Modal's billing export: $16.00728874). On 7 Dec, $0.98 went to two in-image test runs and $1.50 to
  the B200 kit and cold runs. The first of those test runs, at `a4372404`, failed one test on a test-only bug
  (filelock's acquire proxy has no `release()`), fixed in `8bd8d47e`. The second, the green run at `8bd8d47e`, was
  preempted once by Modal and restarted.
- A Mac laptop (not Modal): the early component timings of the prototype, under heavy host load (none of them is a
  result here), and the 7 Dec render of `charts/speedup-kit-runs.png`.

## Agents

Claude Code with claude-opus-5-5 wrote the code and ran the measurements. Codex CLI with gpt-6.2-astra and Claude Code
with claude-fable-5-2 reviewed the code and the evidence; Fable also took the early component timings.
