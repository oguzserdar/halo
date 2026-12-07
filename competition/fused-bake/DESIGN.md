# Fused raw-text bake: design note

Row `gpt-oss-20b-data-processing-cpu16`, category data-processing, track opt-gpt-oss. Halo base `2e91de0e3aab`.
Written on 3 Dec before any code, kept as the plan it was. Steps 0a-1 are implemented and measured; step 2 (a streamed
source) was never built: only the load it would replace was timed, and it was dropped (see the writeup). The estimates below are the pre-code ones, not results. "Astra" is Codex CLI with gpt-6.2-astra and "Fable" is
Claude Code with claude-fable-5-2, the two reviewers named in the writeup's Agents section; Fable's Mac timings were
prototype measurements whose logs were not kept, so they are not evidence here.

## The idea in one line

For a packed raw-text bake, tokenize and pack each 1,000-row batch in the same worker and write only packed rows, so
the intermediate token dataset, the rejected-row filter pass and the separate pack pool never exist.

## Where the time goes today (read in code at 2e91de0e)

| Step | Code | Note |
|---|---|---|
| Tokenizer load, then sample load, serial | `prepare_dataset_tool.py:347-348` | local parquet goes through `load_dataset(builder, data_files=...)` (`loading.py:94`), an Arrow cache conversion; one core per Fable's timing, not re-measured |
| Pool 1: per-row `tokenizer(text)` into Python lists, plus an all-ones mask | `text_rows.py:171-180`, map at `tokenization.py:234` | 100,674,116 tokens written to scratch |
| Pool 2: filter rejected rows, back through Python objects | `tokenization.py:117`, `rejected_rows.py:58` | |
| Pool 3: drop the mask, re-read rows in 1,000-row batches, BFD pack | `preparation.py:133-140`, `coordinated_map.py:446-463` | batches cut from the *filtered* rows (`:451`) |
| Final write | `preparation.py:179` `save_to_disk` | 21,652 rows, 88,351,955 tokens |
| Cache-key hash of the tokenizer backend (`to_str`, json parse, sorted dump, md5) for the tokenize map | `map_cache_key.py:80-91` via `coordinated_map.py:216` | names scratch files no later run reads; 0.92 s per Fable's Mac timing |

## Why the fused output is identical

1. Text-mode rejection is decided by the text alone: a row is rejected only when `text` is not a `str` or is empty
   (`text_rows.py:169`). Overlength text is *not* rejected in text mode (the packer truncates it under `bfd`).
   With `append_eos` and an EOS id, every kept row has at least one token, so `is_valid_example` keeps exactly those.
   So the kept rows, and therefore the exact 1,000-row pack batches, are known from the Arrow column before encoding.
2. The pack already packs each `_PACK_BATCH_ROWS` batch alone and concatenates in order (`coordinated_map.py:426-430`).
   Feeding the same packer (`_TRL_PACKERS[strategy]`) the same batches in the same order gives the same rows.
3. Trap: rejected rows must be removed *before* cutting batches (Astra's boundary trap). Whitespace-only text is kept.

## Method, by step (each step leaves a valid entry)

| Step | What | Public before us? | State |
|---|---|---|---|
| 0a | Batched or offset-free encode | Public: ickma2311, kangyishuai, raunak2007, aymuos15. ickma2311 reported 1.463x whole bake on this row (one run, on its branch, not re-measured here) | `builds_on` |
| 0b | Arrow-side rejection instead of a Python filter | Public: aymuos15, ickma2311, aorfevre, brownzlee | `builds_on` |
| 0c | Rejection inside the tokenize map, no filter pass | Public: kangyishuai, Anandb71, raunak2007 | `builds_on` |
| 0d | Forked workers inherit the tokenizer instead of unpickling it | Public: aymuos15 | `builds_on` |
| 1 | Fused pass: encode+EOS+pack in the same worker per batch, dynamic batch tasks instead of contiguous shards, ordered writer, no intermediate token dataset, no separate pack pool, no cache-key hash | Not found in Fable's 3 Dec scan of public forks (private work invisible) | designed |
| 2 | Streamed parquet source: read only the text column with `ParquetFile.iter_batches`, no Arrow cache conversion | Not found (same scan) | designed; hooks in `run_dataset_preparation` before `bake()`, see below |
| 3 | Write the final layout directly instead of a `save_to_disk` rewrite | Not found | optional, designed |
| 4 | Prefix-bounded encode of documents over the pack length | Not found | out of scope unless 1-2 are measured |

Fallback: any case outside the proven one takes today's path unchanged: chat or VLM mode, no packing, `append_eos`
off or no EOS id, `tokenizer_backend` not `hf`, a slow tokenizer, a non-string text column, a start method other than
fork. The gate is `resolve_one_pass_pack_refusal`, by conditions rather than by caller: it also refuses a multi-rank
run (ranks share a coordinated bake through its cache files), a tokenizer class that replaces part of its call into
the backend (Code Llama's infilling), special-token splitting, a split with a format or transform, a source column
named like an output column, and it encodes 32 kept texts both ways before trusting the batch encode.

Step 2 sits earlier: `load_input_dataset` runs in `run_dataset_preparation` before `bake()`, with
`require_declared_columns` between them. A streamed source must keep that check and needs its own eligibility: a
single local `.parquet` file, no `test_size` (the split cut needs a loaded dataset), the step-1 conditions above.
Everything else loads as today.

Works for more models: nothing is gpt-oss specific. (Historical prediction, not verified: the eight
`*-data-processing-cpu16` rows were expected to run this path; the gpt-oss, Qwen3 and Gemma 4 rows were measured at
`087f7290`, and the final code on the gpt-oss row only.)

## Kit constraints the design must keep (from `scripts/benchmarks/reference/preparation.py` and `reference-benchmarks.md`)

- CPU is counted over every live descendant and the cgroup; cap 1.05 CPU-s per pinned CPU per second. Forked workers
  inherit the pin. Set `TOKENIZERS_PARALLELISM=false` in workers so no Rust thread pool oversubscribes.
- `cold_launches`: head warm-up must stay under 4x its measured median. No cross-launch cache.
- `whole_launch`: launch-to-exit saving must be at least 0.75 of the in-clock saving. No work moved into imports.
- `stage_seconds` comes from the `[op] Main (rank N)...` / `completed` log lines; the fused path should emit them.
- Pool joined before `run_dataset_preparation` returns; no process left running.
- `batch_digests` per 256 rows over `input_ids` and `seq_lengths`, plus `inputs`.

## Exactness items still to verify in code

- Arrow integer width of `input_ids` and `seq_lengths` in the base artifact; the fused writer must match the schema,
  since the digest ignores width.
- `tokenizer(text, add_special_tokens=False, truncation=False)` vs `backend_tokenizer.encode_batch_fast(...)`: same ids,
  including any truncation or padding state set on the backend.
- Both train and test splits; worker count from `resolve_map_num_proc`, never hard-coded.
- The rejected-row report and the "every row dropped" error (`tokenization.py:125-132`) still fire.
- Saved features and format unchanged; metadata stamp unchanged.
- Targeted tests: empty string at a batch boundary, whitespace-only text, equal-length documents, an overlength
  document, a partial final batch, all three packing strategies, two or more tokenizers.

## Expected gain (estimates, not measurements)

Nobody has measured fusion on the kit. Astra estimates it by reading the code; Fable models it from Mac component timings.

| Source | Figure | Basis |
|---|---|---|
| Astra | 1.10-1.22x | code reading; fusion alone with the stock per-row encoder |
| Fable | about 2.2x after step 2 (1.8x after step 1) | component timings on an 8-core Mac, not the kit; unverified |
| Public trick alone on this row | 1.463x | ickma2311's published one-run figure, not re-measured here |

The two designs do not conflict. In seconds: Astra expects fusion to save 2-4 s of a ~22 s bake with the old encoder.
Fable's model goes 15.5 s (public trick) to 13.2 s (step 1) to 10.8 s (step 2), i.e. step 1 saves ~2.3 s on top of
the public trick, the same size as Astra's figure. What we can claim as ours is the step from the public trick onward.
On Fable's model C/B is about 1.17x and D/B about 1.44x: step 1 alone barely clears the 1.10 threshold below, so
step 2 carries the uniqueness claim.

## Ablation arms for the writeup

A base; B public trick only (step 0, still writes the intermediate dataset); C fused (steps 0+1); D fused plus streamed
source (0+1+2). The claim stands only if C/B clears the kit's noise margin (the larger of 1% and 4x the typical
deviation) by a clear amount. Working threshold: C/B at least 1.10x. Below that, the uniqueness claim is thin.

## Measurement

The kit is Linux-only (`os.sched_setaffinity`, `/proc`) and refuses fewer than 16 usable CPUs. This Mac has 8 cores,
so the row cannot be measured here. `compare.py run gpt-oss-20b-data-processing-cpu16 --base 2e91de0e --repeats 3` is
6 measured + 2 warm-up launches, about 35-50 s each: 10-15 minutes on one 16-CPU Linux host.
What each option would time, with nothing implemented yet:
- Free: Mac component timings with a local bench with the image's library versions. Can time a prototype of the fused
  pass against the base path outside the kit. Not the row's number; 8 cores.
- Paid, now: `python scripts/benchmarks/reference/compare.py measure gpt-oss-20b-data-processing-cpu16` inside the
  Halo container on a 16-CPU Linux host (Modal). One launch, about a minute, a few dollars (price unverified). With
  nothing implemented it times the base only: a timestamped kit baseline, not a speedup.
- Paid, after step 1: `compare.py run gpt-oss-20b-data-processing-cpu16 --base 2e91de0e3aab --repeats 3`, 10-15 min.
