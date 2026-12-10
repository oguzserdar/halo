#!/bin/bash
# Run chip/sample_job.py (unchanged) with a plan on a Brev 2x H100 box, in halo:vllm-0.32.0, serving a PUBLIC Hub model
# (no token on the box). Usage: brev_sample.sh <plan.json> <hub repo> <cap minutes>
# Guards: `shutdown -h +cap` on the box itself and `brev stop` from the Mac 5 min later; the box is deleted only after
# the outputs are copied back (or on a failed start). Credits only.
set -uo pipefail
export LC_ALL=C
PLAN=${1:?plan}; HUB=${2:?public hub repo}; CAP=${3:?cap minutes}
NAME=${REUSE:-halo-sample-$(date +%H%M%S)}; TYPE=${TYPE:-dmz.h100x2.pcie}; RATE=${RATE:-5.69}
IMAGE=public.ecr.aws/whitecircle/halo:vllm-0.32.0
C=~/Documents/halo-entry/chip
E=${SAMPLE_SRC:-/tmp/esrc-r2/verilog}
OUT=$C/brev-results/$NAME; mkdir -p "$OUT"
log() { echo "$(date +%H:%M:%S) $*" | tee -a "$OUT/runner.log"; }
log "budget: cap $CAP min x \$$RATE/h = \$$(awk -v m=$CAP -v r=$RATE 'BEGIN{printf "%.2f", m/60*r}') of Brev credit"
( sleep $((CAP*60+300)); echo "$(date +%H:%M:%S) WATCHDOG stop" >> "$OUT/runner.log"; brev stop "$NAME" < /dev/null >> "$OUT/runner.log" 2>&1 ) &
WD=$!
COPIED=no
cleanup() { if [ "$COPIED" = yes ]; then brev stop "$NAME" < /dev/null >> "$OUT/runner.log" 2>&1 && log "stopped $NAME (kept for reuse)" && kill $WD 2>/dev/null
            else log "KEEPING $NAME (outputs not copied); the box and Mac watchdogs stop it"; fi; }
trap cleanup EXIT
rx() { brev exec "$NAME" "$1" < /dev/null; }
if [ -z "${REUSE:-}" ]; then
  brev create "$NAME" --type $TYPE --timeout 900 ${MINDISK:+--min-disk $MINDISK} < /dev/null >> "$OUT/runner.log" 2>&1 || { log "create failed"; COPIED=yes; exit 1; }
else
  brev start "$NAME" < /dev/null >> "$OUT/runner.log" 2>&1 || log "start returned non-zero (may already be running)"
fi
for i in $(seq 1 90); do   # up to 30 min for the box to deploy and its shell to be ready
  brev ls < /dev/null 2>/dev/null | grep -E "^ *$NAME " | grep -q "RUNNING.*READY" && break; sleep 20
done
brev ls < /dev/null 2>/dev/null | grep -E "^ *$NAME " | grep -q "RUNNING.*READY" || { log "box never became ready"; exit 1; }
for i in $(seq 1 10); do rx "sudo shutdown -h +$CAP" >> "$OUT/runner.log" 2>&1 && break; sleep 30; done  # SSH lags READY
rx "true" > /dev/null 2>&1 || { log "box watchdog not set (ssh never came up)"; brev delete "$NAME" < /dev/null; exit 1; }
log "box up; box shutdown in $CAP min"
P=$(mktemp -d); mkdir -p $P/job; cp $C/sample_job_tp.py $P/job/sample_job.py; cp $C/brev_fetch.py $P/job/; cp $C/paid_preflight.py $P/job/; cp "$PLAN" $P/job/plan.json
SECF=""; if [ -n "${HUB_PATH:-}" ]; then SECF=$P/hf.env; ( umask 077; printf 'HF_TOKEN=%s\n' "$(grep '^HF_GRPO_TOKEN=' ~/Documents/halo-entry/halo-private/.env | head -1 | cut -d= -f2- | tr -d "\"'" | tr -d '[:space:]')" > $SECF ); fi
COPYFILE_DISABLE=1 tar --no-mac-metadata --exclude='._*' --exclude='__pycache__' -czf $P/pack.tgz -C $P job -C "$(dirname $E)" verilog || { log "pack failed"; exit 1; }
{ [ -z "$SECF" ] || brev copy $SECF "$NAME:/home/ubuntu/hf.env" < /dev/null >> "$OUT/runner.log" 2>&1; } && brev copy $P/pack.tgz "$NAME:/home/ubuntu/pack.tgz" < /dev/null >> "$OUT/runner.log" 2>&1 || { log "copy failed"; exit 1; }
rx "mkdir -p ~/w ~/g ~/out && tar -xzf ~/pack.tgz -C ~/w && sudo docker pull -q $IMAGE" >> "$OUT/runner.log" 2>&1 || { log "unpack/pull failed"; exit 1; }
rx "sudo docker rm -f smp > /dev/null 2>&1; sudo rm -rf ~/out ~/g; mkdir -p ~/out ~/g; sudo docker run -d --name smp --gpus all ${HUB_PATH:+--env-file /home/ubuntu/hf.env} -e HUB=$HUB -e HUB_PATH=${HUB_PATH:-} -e TP=${TP:-2} -e VLLM_CHAT_TEMPLATE_RENDER_TIMEOUT=300 --ipc=host --shm-size=32g -v ~/w/verilog:/verilog -v ~/w/job:/job -v ~/g:/g -v ~/out:/out \
  --entrypoint bash $IMAGE -lc 'python3 /job/brev_fetch.py && cd /verilog && /usr/bin/python3 -u /job/sample_job.py /out/run /job/plan.json \$(( \$(date +%s) + $CAP*60 - 900 )); echo EXIT \$? > /out/EXIT'; sleep 5; rm -f /home/ubuntu/hf.env" >> "$OUT/runner.log" 2>&1
log "running"
while true; do
  sleep 120
  st=$(rx "cat ~/out/EXIT 2>/dev/null; ls ~/out/run 2>/dev/null | tr '\n' ' '; wc -l ~/out/run/*.jsonl 2>/dev/null | tail -1" 2>/dev/null)
  echo "$(date +%H:%M:%S) $st" >> "$OUT/progress.log"
  echo "$st" | grep -q "^EXIT" && break
  rx "true" > /dev/null 2>&1 || { log "box unreachable (stopped?)"; exit 1; }
done
brev copy "$NAME:/home/ubuntu/out/run" "$OUT/" < /dev/null >> "$OUT/runner.log" 2>&1 && COPIED=yes
rx "sudo docker logs smp 2>&1 | tail -40" > "$OUT/docker.tail" 2>&1
log "done: $(echo "$st" | head -1); copied=$COPIED; files: $(ls "$OUT/run" 2>/dev/null | tr '\n' ' ')"
grep -q "^EXIT 0" <<< "$st"
