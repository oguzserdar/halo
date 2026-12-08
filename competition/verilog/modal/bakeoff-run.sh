# Nebius teacher bake-off. Runs only after: the isolation report is green, and Astra signed off on 7c523176 and the
# paid gate (owner, 5 Dec). Estimate first (official prices, no paid request), then the run: 50 training questions x 2
# answers x 6 models, thinking off, max_tokens 2048, $5 global cap counting in-flight worst cases, stop on first error.
set -eu
WAIVER="owner 5 Dec, training set digest 0deb0700f3b1c8c1811683941edaa8ddb16d421095c4ad7dccc7995d924891ab: start on the training pool now; training questions only, held-out report not needed; a later-dropped training item costs a few cents"
V="$HOME/Documents/halo-entry/wt/chip-merge/competition/verilog"
OUT="$HOME/Documents/halo-entry/chip/nebius/run-$(date -u +%Y%m%dT%H%MZ)"
cd "$HOME/Documents/halo-entry/chip"
VERILOG_DIR="$V" python3 nebius_bakeoff.py --tasks items/train-seed1 --env-file "$HOME/Documents/halo-entry/halo-private/.env" \
  --out "$OUT" --cap-usd 5 --questions 50 --answers 2 --max-errors 1 --owner-waiver "$WAIVER" --estimate-only
[ "${1:-}" = "--go" ] || { echo "estimate only; rerun with --go to buy answers"; exit 0; }
VERILOG_DIR="$V" python3 nebius_bakeoff.py --tasks items/train-seed1 --env-file "$HOME/Documents/halo-entry/halo-private/.env" \
  --out "$OUT" --cap-usd 5 --questions 50 --answers 2 --max-errors 1 --owner-waiver "$WAIVER"
