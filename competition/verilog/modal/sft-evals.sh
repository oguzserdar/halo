# The SFT epoch or checkpoint evals (lead, 5 Dec): one 32k thinking-on eval per checkpoint the run delivered, each
# the base eval of its set (eval-base-<set>-n1-think-32k.json: dev $11.04, val $8.01 worst case each) but for the
# served checkpoint, all reserved in one ledger write and run in parallel (eval_pair --single ... --like).
#   E_SRC=<clean export of competition/verilog> [E_REPO=<its git checkout>] chip/sft-evals.sh <modal_G stamp> \
#       <expected checkpoints: 3 for SFT v2, 2 for SFT v3> [dev|val, default dev] [--go]
# Reads G-results/<stamp>/delivered.json (modal_G writes it after a finished run: paths, or path and size records)
# and refuses anything but that many checkpoints. Without --go it writes the plans and prints their worst cases;
# nothing is reserved or rented.
set -eu
USAGE="usage: sft-evals.sh <modal_G stamp> <expected checkpoints> [dev|val] [--go]"
STAMP="${1:?$USAGE}"
EXPECTED="${2:?$USAGE}"
SET=dev
GO=
for word in "${@:3}"; do
    case "$word" in
        dev|val) SET="$word" ;;
        --go) GO=1 ;;
        *) echo "$USAGE" >&2; exit 2 ;;
    esac
done
case "$SET" in dev) CAP=11.04 ;; val) CAP=8.01 ;; esac
LIKE="eval-base-$SET-n1-think-32k.json"
: "${E_SRC:?set E_SRC to the clean export of competition/verilog the evals run}"
cd "$(dirname "$0")"
RESULTS="${SFT2_RESULTS:-G-results}"
OUT_DIR="${SFT2_OUT:-.}"
mkdir -p "$OUT_DIR"
MODAL_PYTHON="${MODAL_PYTHON:-$HOME/.modal-venv/bin/python}"  # eval_pair starts modal_sample, which imports modal
STEPS=$(python3 - "$RESULTS/$STAMP/delivered.json" "$EXPECTED" <<'PY'
import json, re, sys
entries = json.load(open(sys.argv[1]))
paths = [e["path"] if isinstance(e, dict) else e for e in entries]
steps = [re.fullmatch(r"sft/checkpoint-(\d+)/resume_adapter", str(p)) for p in paths]
if len(paths) != int(sys.argv[2]) or not all(steps):
    sys.exit(f"{sys.argv[1]}: expected {sys.argv[2]} checkpoints, got {paths}")
print(",".join(m.group(1) for m in steps))
PY
)
OUT="$OUT_DIR/eval-sft-$SET-n1-think-32k-$STAMP.json"
VERILOG_DIR="${VERILOG_DIR:-$E_SRC}" python3 make_eval_plan.py --model sft --sft-run "$STAMP" --sft-steps "$STEPS" \
    --sets "$SET" --n 1 --max-tokens 32768 --thinking on --seeds 1234 --out "$OUT"
PLANS=()
for step in ${STEPS//,/ }; do PLANS+=("$OUT_DIR/eval-sft-$SET-n1-think-32k-$STAMP-step$step.json"); done
VERILOG_DIR="${VERILOG_DIR:-$E_SRC}" python3 -c 'import sys; from pathlib import Path; import eval_budget
for p in sys.argv[1:]: print(p, "worst case $" + str(eval_budget.plan_usd(Path(p))))' "${PLANS[@]}"
[ -n "$GO" ] || { echo "estimate only; rerun with --go to reserve and launch the evals"; exit 0; }
HALO_BUDGET_LEDGER=budget-2026-12-05.json HALO_RUNS_LOG=RUNS-2026-12-05.jsonl \
    "$MODAL_PYTHON" eval_pair.py --single "${PLANS[@]}" "$CAP" --like "$LIKE"
