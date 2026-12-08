#!/bin/bash
# Waits for the 600x4 loop to finish and the pool isolation to pass, then samples pool720 x4 on Nebius (loops on errors).
cd ~/Documents/halo-entry/chip
until grep -q "^done\|billing stop" nebius/loop600.status 2>/dev/null; do sleep 120; done
grep -q "billing stop" nebius/loop600.status && { echo "600 run hit a billing stop: pool not started" >> nebius/pool720.status; exit 2; }
until grep -q "^exit" /tmp/iso-pool.log; do sleep 120; done
grep -q "^exit 0" /tmp/iso-pool.log || { echo "pool isolation failed: pool not started" >> nebius/pool720.status; exit 3; }
[ -f nebius/pool720.go ] || { echo "waiting for lead's go file" >> nebius/pool720.status; until [ -f nebius/pool720.go ]; do sleep 60; done; }
for i in $(seq 1 30); do
  VERILOG_DIR=~/Documents/halo-entry/wt/chip-merge/competition/verilog ~/Documents/halo-entry/venv-tok/bin/python nebius_lightning.py --tasks items-pool/train-seed11 --task-ids ~/Documents/halo-entry/chip/pool720.json --isolation-report ~/Documents/halo-entry/wt/chip-merge/competition/verilog/data/isolation-report-pool.json --env-file ~/Documents/halo-entry/halo-private/.env --tokenizer ~/Documents/halo-entry/lightning-tokenizer/tokenizer.json --out ~/Documents/halo-entry/chip/nebius/lightning-pool720-n4 --n 4 --seed 20261208 --cap-usd 25 --concurrency 24 --max-errors 200 > nebius/lightning-pool720-n4.loop$i.log 2>&1
  rc=$?; echo "loop $i rc $rc" >> nebius/pool720.status
  grep -q "billing stop" nebius/lightning-pool720-n4.loop$i.log && { echo "billing stop: halt" >> nebius/pool720.status; exit 2; }
  [ $rc -eq 0 ] && { echo done >> nebius/pool720.status; exit 0; }
  sleep 30
done
