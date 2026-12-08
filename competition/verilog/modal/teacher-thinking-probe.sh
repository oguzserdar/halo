# Thinking-on probe (owner, 5 Dec): Kimi-K3.1-Pro, 5 training questions x 1 answer at one reasoning effort, temperature
# 1.0, top_p 0.95 (Kimi's K3 settings), max_tokens 16384 (reasoning and answer share it; Kimi recommends >= 16000),
# $0.90 hard cap per effort (lead, 5 Dec: 5 answers fit at the worst case, $0.168 each; high and low: $1.80 together), one request at a time so the first error stops the rest (astra-probe2). Estimate first (official prices, no
# paid request); rerun with --go to buy. Then, with both efforts done: VERILOG_DIR="$V" python3 teacher_quote.py nebius/probe-thinking-{high,low}-5x1/moonshotai_Kimi-K3.1-Pro.jsonl
set -eu
EFFORT="${1:?usage: teacher-thinking-probe.sh high|low [--go]}"
case "$EFFORT" in high|low) ;; *) echo "the probe runs high or low"; exit 2;; esac
WAIVER="owner 5 Dec, training set digest 0deb0700f3b1c8c1811683941edaa8ddb16d421095c4ad7dccc7995d924891ab: start on the training pool now; training questions only, held-out report not needed; a later-dropped training item costs a few cents"
V="$HOME/Documents/halo-entry/wt/chip-merge/competition/verilog"
OUT="$HOME/Documents/halo-entry/chip/nebius/probe-thinking-$EFFORT-5x1"
cd "$HOME/Documents/halo-entry/chip"
ARGS=(--tasks items/train-seed1 --env-file "$HOME/Documents/halo-entry/halo-private/.env" --out "$OUT" --cap-usd 0.90
      --questions 5 --answers 1 --models moonshotai/Kimi-K3.1-Pro --max-errors 1 --concurrency 1 --owner-waiver "$WAIVER"
      --thinking on --reasoning-effort "$EFFORT" --max-tokens 16384 --temperature 1.0 --top-p 0.95)
VERILOG_DIR="$V" python3 nebius_bakeoff.py "${ARGS[@]}" --estimate-only
[ "${2:-}" = "--go" ] || { echo "estimate only; rerun with --go to buy answers"; exit 0; }
VERILOG_DIR="$V" python3 nebius_bakeoff.py "${ARGS[@]}"
