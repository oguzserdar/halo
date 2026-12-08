#!/usr/bin/env python3
"""The arithmetic behind COST.md. Every input is either cited from Halo at 80c3e90 or a labelled ASSUMPTION.
Run: python3 cost_model.py [--completion-tokens 600] [--price 3.5 --price 6.0]"""

import argparse

# ---- cited (Halo 80c3e90)
GRPO_TOK_S_PER_RANK = 1004      # agent-docs/models/nemotron-h.md:57, offline GRPO, 8x H200, full fine-tune, SDPA
RANKS = 8                       # the recipe's one 8-GPU node, expert_parallel_size 8 (recipe header lines 1-3, 14)
WEIGHTS_GB = 63                 # nemotron-h.md:35 "63 GB gathered"
SAVE_GIB = 59                   # recipe line 47 "each save ~59 GiB"; nemotron-h.md:44 "59 GiB on disk"
ROWS_PER_STEP_REAL = 1 * 8 * 8  # per_device 1 x grad-accum 8 x 8 ranks (configs/...-real.yaml)
ROWS_PER_STEP_SMOKE = 1 * 1 * 8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-tokens", type=int, default=350, help="ASSUMPTION: longest prompt 1,122 chars")
    ap.add_argument("--completion-tokens", type=int, default=600, help="ASSUMPTION: reasoning off; ~3000 if on")
    ap.add_argument("--serve-tok-s", type=float, default=1500, help="ASSUMPTION: decode tok/s per TP-2 vLLM server")
    ap.add_argument("--download-mb-s", type=float, default=200, help="ASSUMPTION: Hub download rate")
    ap.add_argument("--load-min", type=float, default=15, help="ASSUMPTION: image pull + model load per launch")
    ap.add_argument("--write-gb-s", type=float, default=1.0, help="ASSUMPTION: checkpoint write rate")
    ap.add_argument("--price", type=float, action="append", help="USD per GPU-hour (ASSUMPTION)")
    a = ap.parse_args()
    prices = a.price or [3.5, 6.0]
    lc, lp = a.completion_tokens, a.prompt_tokens

    def gen(rows):
        return rows * lc

    phases = {}
    dl_h = WEIGHTS_GB * 1000 / a.download_mb_s / 3600
    # Calibration: 16 train prompts x 8 completions on one TP-2 server (2 GPUs).
    cal_tok = gen(16 * 8)
    phases["calibration sample (2 GPUs)"] = (2, dl_h + a.load_min / 60 + cal_tok / a.serve_tok_s / 3600, cal_tok)
    # Smoke: 10 steps of 8 rows on 8 GPUs.
    smoke_step_s = ROWS_PER_STEP_SMOKE * (lp + lc) / (GRPO_TOK_S_PER_RANK * RANKS)
    phases["smoke run, 10 steps (8 GPUs)"] = (8, dl_h + a.load_min / 60 + 10 * smoke_step_s / 3600, 0)
    # Real: data 16 x 16 on 2 GPUs, then 16 steps of 64 rows on 8 GPUs, one save.
    data_tok = gen(16 * 16)
    real_step_s = ROWS_PER_STEP_REAL * (lp + lc) / (GRPO_TOK_S_PER_RANK * RANKS)
    save_h = SAVE_GIB * 1.0737 / a.write_gb_s / 3600
    phases["real data, 16 x 16 (2 GPUs)"] = (2, a.load_min / 60 + data_tok / a.serve_tok_s / 3600, data_tok)
    # save_steps 4 over 16 steps: 4 saves (save_total_limit 1 keeps only the newest on disk).
    phases["real run, 16 steps + 4 saves (8 GPUs)"] = (8, a.load_min / 60 + 16 * real_step_s / 3600 + 4 * save_h, 0)
    # Eval: 8 held-out x 16 samples, base and tuned, each its own TP-2 server.
    eval_tok = gen(8 * 16) * 2
    phases["eval base + tuned (2 GPUs each)"] = (2, 2 * a.load_min / 60 + eval_tok / a.serve_tok_s / 3600, eval_tok)

    print(f"inputs: prompt {lp} tok, completion {lc} tok, serve {a.serve_tok_s:.0f} tok/s, download "
          f"{a.download_mb_s:.0f} MB/s, load {a.load_min:.0f} min/launch, write {a.write_gb_s} GB/s")
    print(f"training throughput (cited): {GRPO_TOK_S_PER_RANK} tok/s/rank x {RANKS} = "
          f"{GRPO_TOK_S_PER_RANK * RANKS} tok/s; real step {real_step_s:.1f} s, smoke step {smoke_step_s:.2f} s")
    print(f"weights download {WEIGHTS_GB} GB: {dl_h * 60:.1f} min; one save {SAVE_GIB} GiB: {save_h * 60:.1f} min")
    print(f"{'phase':40s} {'GPUs':>4s} {'wall h':>7s} {'GPU-h':>6s} {'gen tok':>9s} " +
          " ".join(f"{'$@' + str(p):>8s}" for p in prices))
    tot = 0.0
    for name, (gpus, hours, tok) in phases.items():
        gh = gpus * hours
        tot += gh
        print(f"{name:40s} {gpus:>4d} {hours:>7.2f} {gh:>6.2f} {tok:>9d} " +
              " ".join(f"{gh * p:>8.2f}" for p in prices))
    print(f"{'total (no contingency)':40s} {'':>4s} {'':>7s} {tot:>6.2f} {'':>9s} " +
          " ".join(f"{tot * p:>8.2f}" for p in prices))
    print(f"{'total x3 contingency (debug, retries)':40s} {'':>4s} {'':>7s} {3 * tot:>6.2f} {'':>9s} " +
          " ".join(f"{3 * tot * p:>8.2f}" for p in prices))


if __name__ == "__main__":
    main()
