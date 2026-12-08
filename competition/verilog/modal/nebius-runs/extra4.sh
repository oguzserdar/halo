#!/bin/bash
# The 4 extra tries on questions with no Lightning pass (owner, 6 Dec): the 600 set, then the pool. Each run loops on
# errors (a fresh process resumes; slots with an open or paid intent are never re-bought) and halts on a billing stop.
cd ~/Documents/halo-entry/chip
[ -f nebius/extra4.go ] || { echo "no go file" >> nebius/extra4.status; exit 3; }
run() {  # name verilog_dir tasks task_ids seed cap extra_args
  for i in $(seq 1 5); do
    VERILOG_DIR=$2 ~/Documents/halo-entry/venv-tok/bin/python nebius_lightning.py --tasks $3 --task-ids $4 \
      --env-file ~/Documents/halo-entry/halo-private/.env \
      --tokenizer ~/Documents/halo-entry/lightning-tokenizer/tokenizer.json \
      --out ~/Documents/halo-entry/chip/nebius/$1 --n 4 --seed $5 --cap-usd $6 --concurrency 24 \
      --max-errors 200 --id-tag r$5 $7 > nebius/$1.loop$i.log 2>&1
    rc=$?; echo "$1 loop $i rc $rc" >> nebius/extra4.status
    # A stop mid-run is logged as "stopping:" (its reason as the run's why); one before the run as "billing stop".
    if grep -qE "billing stop|stopping:" nebius/$1.loop$i.log || grep -q '"stop"' nebius/$1/lightning.jsonl.ledger.jsonl 2>/dev/null; then
      echo "$1 billing stop: halt" >> nebius/extra4.status; exit 2
    fi
    [ $rc -eq 0 ] && { echo "$1 done" >> nebius/extra4.status; return 0; }
    sleep 30
  done
  echo "$1 stopped after 5 loops" >> nebius/extra4.status
}
run lightning-train600-extra4 ~/Documents/halo-entry/wt/chip-eval5/competition/verilog items/train-seed1 \
  ~/Documents/halo-entry/chip/nebius/unsolved-train600-round1.json 20261209 2 ""
run lightning-pool720-extra4 ~/Documents/halo-entry/wt/chip-merge/competition/verilog items-pool/train-seed11 \
  ~/Documents/halo-entry/chip/nebius/unsolved-pool720-round1.json 20261210 8 \
  "--isolation-report ~/Documents/halo-entry/wt/chip-merge/competition/verilog/data/isolation-report-pool.json"
echo "all done" >> nebius/extra4.status
