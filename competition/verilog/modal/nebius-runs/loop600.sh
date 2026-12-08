#!/bin/bash
cd ~/Documents/halo-entry/chip
for i in $(seq 1 30); do
  VERILOG_DIR=~/Documents/halo-entry/wt/chip-eval5/competition/verilog ~/Documents/halo-entry/venv-tok/bin/python nebius_lightning.py --tasks items/train-seed1 --env-file ~/Documents/halo-entry/halo-private/.env --tokenizer ~/Documents/halo-entry/lightning-tokenizer/tokenizer.json --out ~/Documents/halo-entry/chip/nebius/lightning-train600-n4 --n 4 --seed 20261207 --cap-usd 20 --concurrency 24 --max-errors 200 > nebius/lightning-train600-n4.loop$i.log 2>&1
  rc=$?; echo "loop $i rc $rc" >> nebius/loop600.status
  grep -q "billing stop" nebius/lightning-train600-n4.loop$i.log && { echo "billing stop: halt" >> nebius/loop600.status; exit 2; }
  [ $rc -eq 0 ] && { echo done >> nebius/loop600.status; exit 0; }
  sleep 30
done
