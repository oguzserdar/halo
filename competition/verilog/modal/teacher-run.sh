# Kimi-K3.1-Pro thinking-on teacher runs (owner, 5 Dec) on items/train-seed1, temperature 1.0, top_p 0.95 (NVIDIA's
# and Kimi's K3 setting), max_tokens 32768 (reasoning and answer share it), one output folder and one cap per effort:
#   low   600 questions x 1   cap $6    expected $1.95 (low probe: $0.00325 per answer, 5/5 passed)
#   high  600 questions x 1   cap $9    expected $2.69 (high probe: $0.00448 per answer, 5/5 passed)
#   max   the 222 FSM-style questions (traffic 82, counter 52, shiftreg 44, vending 32, handshake 12) x 2   cap $40
#         unmeasured; at high's rate $1.99; the cap admits a mean of up to ~$0.09 (~9,000 tokens) per answer
# Caps together $55, inside tonight's Nebius $70. Every answer at max_tokens would cost $198.98 (low), $198.98 (high)
# and $147.25 (max) at $0.33 a request (prompt bound 1,979 tokens at $2/M, 32,768 at $10/M): the caps bound the spend,
# enforced at admission (billed plus the worst case of every request in flight never passes the cap), so a run that
# reaches its cap stops and resumes with a higher one. low and high caps are 3x their probe's measured cost.
# Concurrency 6, the sender's tested ceiling (Nebius allows 1,000 requests and 2M tokens a minute); --max-errors 1 and
# the persistent billing stops: the first failure stops new requests and at most 5 in flight finish (worst $1.66).
# Every answer is kept with its verdict (passing traces are selected from <out>/*.jsonl.verdicts.jsonl later).
# Estimate first (official prices, no paid request); rerun with --go to buy. A rerun resumes.
set -eu
EFFORT="${1:?usage: teacher-run.sh low|high|max [--go]}"
case "$EFFORT" in
  low) QUESTIONS=600 ANSWERS=1 CAP=6 FAMILIES= OUT=teacher-kimi-think-low-600x1 ;;
  high) QUESTIONS=600 ANSWERS=1 CAP=9 FAMILIES= OUT=teacher-kimi-think-high-600x1 ;;
  max) QUESTIONS=222 ANSWERS=2 CAP=40 FAMILIES=traffic,vending,handshake,counter,shiftreg OUT=teacher-kimi-think-max-fsm222x2 ;;
  *) echo "the teacher runs use effort low, high or max"; exit 2;;
esac
WAIVER="owner 5 Dec, training set digest 0deb0700f3b1c8c1811683941edaa8ddb16d421095c4ad7dccc7995d924891ab: start on the training pool now; training questions only, held-out report not needed; a later-dropped training item costs a few cents"
V="$HOME/Documents/halo-entry/wt/chip-merge/competition/verilog"
cd "$HOME/Documents/halo-entry/chip"
ARGS=(--tasks items/train-seed1 --env-file "$HOME/Documents/halo-entry/halo-private/.env"
      --out "$HOME/Documents/halo-entry/chip/nebius/$OUT" --cap-usd "$CAP" --questions "$QUESTIONS" --answers "$ANSWERS"
      --models moonshotai/Kimi-K3.1-Pro --max-errors 1 --concurrency 6 --owner-waiver "$WAIVER" --thinking on
      --reasoning-effort "$EFFORT" --max-tokens 32768 --temperature 1.0 --top-p 0.95)
[ -n "$FAMILIES" ] && ARGS+=(--families "$FAMILIES")
VERILOG_DIR="$V" python3 nebius_bakeoff.py "${ARGS[@]}" --estimate-only
[ "${2:-}" = "--go" ] || { echo "estimate only; rerun with --go to buy answers"; exit 0; }
VERILOG_DIR="$V" python3 nebius_bakeoff.py "${ARGS[@]}"
