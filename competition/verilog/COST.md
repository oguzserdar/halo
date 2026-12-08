# Cost estimate (ESTIMATE, not a quote)

Every number below comes from `python3 cost_model.py`. Inputs are either cited from Halo at 80c3e90 or marked
ASSUMPTION. Rerun the script with your own values; GPU price is a parameter.

## Cited inputs

| Input | Value | Source (Halo 80c3e90) |
|---|---|---|
| Offline GRPO training throughput | 1,004 tok/s per rank, 8 ranks (8x H200, full fine-tune) | `agent-docs/models/nemotron-h.md:57`; recipe header lines 1-3 |
| Memory on that run | 42.0 GiB peak allocated, 44.5 GiB reserved (rank 0) | `nemotron-h.md:57` |
| Weights | 63 GB | `nemotron-h.md:35` |
| One saved export | ~59 GiB | recipe line 47; `nemotron-h.md:44` |
| Rows per optimizer step | 1 per device x 8 grad-accum x 8 ranks = 64 (real), 8 (smoke) | our configs |

The SFT step time (6.53 s, `nemotron-h.md:47`) is not used: it is a different trainer.

## Assumptions (change them in `cost_model.py`)

| Assumption | Default | Why it matters |
|---|---|---|
| Prompt tokens | 350 | longest prompt is 1,122 characters; no tokenizer was run |
| Completion tokens | 600 (reasoning off); 3,000 tested (reasoning on) | measured in the calibration step (`usage` is saved) |
| vLLM decode rate | 1,500 tok/s per TP-2 server | no Halo measurement for Lightning serving |
| Hub download | 200 MB/s | provider-dependent |
| Image pull + model load | 15 min per launch | not measured anywhere we could cite |
| Checkpoint write | 1 GB/s | storage-dependent |
| GPU price | $3.50 and $6.00 per GPU-hour, as two examples | provider-dependent |

## Formulas

- generation tokens = prompts x completions per prompt x completion tokens
- training step time = rows per step x (prompt + completion tokens) / (1,004 x 8 tok/s)
- phase GPU-hours = GPUs x (download + load + compute + save) hours

## Result (completion 600 tokens)

| Phase | GPUs | Wall h | GPU-h | Generated tokens | $ at 3.50 | $ at 6.00 |
|---|---:|---:|---:|---:|---:|---:|
| Calibration sample: 16 prompts x 8 | 2 | 0.35 | 0.70 | 76,800 | 2.46 | 4.22 |
| Smoke run: 10 steps | 8 | 0.34 | 2.72 | 0 | 9.52 | 16.33 |
| Real data: 16 prompts x 16 | 2 | 0.28 | 0.56 | 153,600 | 1.95 | 3.34 |
| Real run: 16 steps + four 59 GiB saves (one kept) | 8 | 0.35 | 2.83 | 0 | 9.91 | 16.99 |
| Eval: base and tuned, 8 tasks x 16 each | 2 | 0.53 | 1.06 | 153,600 | 3.70 | 6.34 |
| **Total** | | | **7.87** | | **27.55** | **47.22** |
| **Total x3 for debugging and retries** | | | **23.6** | | **83** | **142** |

Derived along the way: training step 7.6 s (real) and 0.95 s (smoke); downloading the 63 GB weights takes 5.2 min;
one 59 GiB save takes 1.1 min. With 3,000-token completions (reasoning on) the total is 9.17 GPU-h
($32 to $55), or 27.5 GPU-h with x3.

## What this says

Compute is not the cost. Every phase is dominated by fixed overheads: pulling the image, downloading and loading 63 GB,
and the minimum billing unit of the provider. A provider that bills a whole 8-GPU node per hour turns each phase into
8 GPU-hours, so the real bill is more likely set by how many separate launches are needed than by the arithmetic
above. Doing calibration, smoke run, real data, real run and eval in one node session is the cheapest plan once the
calibration go/no-go has passed.

Not included: storage for checkpoints (59 GiB each), egress, and any time spent on a node waiting for a human.
