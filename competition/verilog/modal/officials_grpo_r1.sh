#!/bin/bash
# Official seeds one at a time on Modal; after each, settle its reservation from Modal's bill (halo-chip-e today, minus
# what earlier runs today already settled), +10% margin, never above the cap. Stops on the first failure.
set -u
cd ~/Documents/halo-entry/chip
X=/tmp/export-official-0e689b53/competition/verilog
SETTLED=3.10   # halo-chip-e today already accounted for (the dev eval)
for s in 1234 2234 3234; do
  E_SRC=$X VERILOG_DIR=$X E_REPO=~/Documents/halo-entry/wt/chip-merge/competition/verilog \
    HALO_BUDGET_LEDGER=budget-2026-12-05.json HALO_RUNS_LOG=RUNS-2026-12-05.jsonl caffeinate -dimsu \
    ~/.modal-venv/bin/python eval_pair.py --single evals9/official-grpo-r1-s$s.json 10.69 --like evals7/official-base-s$s.json \
    > evals9/official-grpo-r1-s$s.log 2>&1 < /dev/null
  rc=$?; echo "s$s exit $rc"; [ $rc -eq 0 ] || { tail -4 evals9/official-grpo-r1-s$s.log; exit 1; }
  sleep 300   # let Modal's hourly bill catch up
  RUN=$(python3 -c "import json;print(json.load(open('budget-2026-12-05.json'))['reservations'][-1]['run'])")
  NEW=$(~/.modal-venv/bin/modal billing report --for today -r h --json 2>/dev/null | python3 -c "
import json,sys;rows=json.load(sys.stdin);print(sum(float(r['cost']) for r in rows if r['description']=='halo-chip-e'))")
  CH=$(python3 -c "print(round(min(10.69, max(0.5, ($NEW - $SETTLED) * 1.1)), 2))")
  python3 -c "
import sys; from decimal import Decimal; from pathlib import Path
sys.path.insert(0,'.'); import budget_ledger
print('settled $RUN at $CH, left', budget_ledger.settle(Path('budget-2026-12-05.json'),'$RUN',Decimal('$CH')))"
  SETTLED=$NEW
done
echo OFFICIALS_DONE
