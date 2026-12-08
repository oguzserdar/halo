#!/bin/bash
# gpt-oss-120b fallback (owner, 6 Dec): only the pool questions Lightning never passed after both rounds, 2 answers each
# as on the hard 158; at most one passing row per question is kept later (build_sft_rows --teacher-only-unsolved).
cd ~/Documents/halo-entry/chip
V=~/Documents/halo-entry/wt/chip-merge/competition/verilog
grep -q "lightning-pool720-extra4 done\|lightning-pool720-extra4 stopped after" nebius/extra4.status || { echo "extra4 not finished" >> nebius/gptoss-pool.status; exit 3; }
grep -q "billing stop" nebius/extra4.status && { echo "extra4 hit a billing stop: not started" >> nebius/gptoss-pool.status; exit 2; }
# Every extra Lightning slot must be answered or booked as paid; one merely not sent (after a wall-clock timeout) means a
# question did not get its 4 extra tries, so gpt-oss is not bought yet.
python3 -c "
import json, sys
s = json.load(open('nebius/lightning-pool720-extra4/summary.json'))['model']
want = 4 * len(json.load(open('nebius/unsolved-pool720-round1.json'))['tasks'])
got = s['answered'] + len(s['outstanding_requests']) + len(s['paid_unanswered'])
sys.exit(0 if got == want else f'{want - got} extra slots never sent')
" 2>> nebius/gptoss-pool.status || { echo "extra4 left slots unsent: not started" >> nebius/gptoss-pool.status; exit 5; }
[ -f nebius/unsolved-pool720-final.json ] || VERILOG_DIR=$V python3 select_unsolved.py --tasks items-pool/train-seed11 \
  --task-ids pool720.json --no-stepf --nebius-verdicts nebius/lightning-pool720-n4/lightning.jsonl.verdicts.jsonl \
  --nebius-verdicts nebius/lightning-pool720-extra4/lightning.jsonl.verdicts.jsonl --out nebius/unsolved-pool720-final.json \
  > nebius/unsolved-pool720-final.log 2>&1 || { echo "selection failed" >> nebius/gptoss-pool.status; exit 4; }
VERILOG_DIR=$V ~/Documents/halo-entry/venv-tok/bin/python nebius_bakeoff.py --tasks items-pool/train-seed11 \
  --task-ids ~/Documents/halo-entry/chip/nebius/unsolved-pool720-final.json --models openai/gpt-oss-120b --answers 2 --seed 20261211 --cap-usd 3 \
  --thinking on --reasoning-effort high --max-tokens 32768 --temperature 1.0 --top-p 0.95 \
  --isolation-report $V/data/isolation-report-pool.json \
  --env-file ~/Documents/halo-entry/halo-private/.env \
  --out ~/Documents/halo-entry/chip/nebius/gptoss-pool-final-n2 > nebius/gptoss-pool.log 2>&1
echo "rc $?" >> nebius/gptoss-pool.status
