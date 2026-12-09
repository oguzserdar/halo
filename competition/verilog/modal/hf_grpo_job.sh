#!/bin/bash
# GRPO and its checks on Hugging Face Jobs, 1x H200 (owner, 9 Dec; Brev stays the backup).
#   hf_grpo_job.sh check   [timeout]   GPU, disk, /dev/shm, RAM, image + Halo import, and the GRPO YAML parsed by
#                                      Halo's own parser in the image. Default 20m.
#   hf_grpo_job.sh measure [timeout]   5 optimizer steps on the real groups with efficiency metrics, a save at step 5
#                                      (merged model + adapter), then the adapter uploaded to the save repo under
#                                      rehearsal/ and verified. Default 75m.
#   hf_grpo_job.sh train   <timeout>   the full run (owner's yes, 9 Dec). While it trains, every finished checkpoint
#                                      (trainer_state.json written) has its adapter uploaded under train-<stamp>/ and
#                                      verified; at the end the final checkpoint is uploaded whole (merged model) and
#                                      verified. A crash still uploads every finished checkpoint's adapter first.
# The job runs on the account behind HF_JOBS_TOKEN (halo-private/.env), whose credits pay; --timeout is the
# server-side hard stop. Code and rows go in as a read-only mount of a local folder (synced by HF to a private bucket
# of that account). The save repo's write token (HF_GRPO_TOKEN) is a job secret named HF_TOKEN, sent only when the job
# uploads, and never printed; neither token is ever on a command line.
set -uo pipefail
export LC_ALL=C
MODE=${1:?check|measure|train}
case $MODE in check) TO=${2:-40m};; measure) TO=${2:-75m};; train) TO=${2:?timeout};; *) echo "mode?"; exit 2;; esac
REPO=oguzserdar/halo-grpo-r1
IMAGE=public.ecr.aws/whitecircle/halo:hopper-1.3.0
WT=~/Documents/halo-entry/wt/chip-cd
ROWS=${ROWS:-~/Documents/halo-entry/chip/grpo-r1}
ROW_FILES=${ROW_FILES:-"train600-16k pool-16k"}   # built files -> train600.jsonl, pool.jsonl as the YAML names them
ENVF=~/Documents/halo-entry/halo-private/.env
C=~/Documents/halo-entry/chip
CFG=competition/verilog/configs/offline-grpo-lightning-verilog-lora-h200.yaml
STAMP=$(date +%Y%m%d-%H%M%S)
OUT=$C/hfjobs-results/$MODE-$STAMP; mkdir -p "$OUT"
log() { echo "$(date +%H:%M:%S) $*" | tee -a "$OUT/runner.log"; }
grep -q '^HF_JOBS_TOKEN=' "$ENVF" || { echo "HF_JOBS_TOKEN missing in $ENVF; nothing started"; exit 2; }
grep -q '^HF_GRPO_TOKEN=' "$ENVF" || { echo "HF_GRPO_TOKEN missing in $ENVF; nothing started"; exit 2; }
value() { grep "^$1=" "$ENVF" | head -1 | cut -d= -f2- | tr -d "\"'"; }

# The shipped folder: the chip-cd checkout's tracked and new files (no pool items) plus the GRPO rows.
SHIP=$(mktemp -d)/halo
mkdir -p "$SHIP/competition/verilog/data/grpo-r1"
(cd "$WT" && git ls-files -z --cached --others --exclude-standard | grep -zv '^competition/verilog/items-pool/' \
  | tar --null -cf - -T -) | tar -xf - -C "$SHIP" || { log "ship failed"; exit 1; }
read -r R1 R2 <<< "$ROW_FILES"
cp "$ROWS/$R1.jsonl" "$SHIP/competition/verilog/data/grpo-r1/train600.jsonl" || exit 1
cp "$ROWS/$R2.jsonl" "$SHIP/competition/verilog/data/grpo-r1/pool.jsonl" || exit 1
for f in train600 pool; do test -s "$SHIP/competition/verilog/data/grpo-r1/$f.jsonl" || { log "rows $f missing"; exit 1; }; done
grep -q '^max_completion_length: 16384' "$SHIP/$CFG" || { log "config cap is not 16384"; exit 1; }
# One tarball, not ~10k small files: the bucket mount fetches each file lazily.
PACK=$(mktemp -d); tar -czf "$PACK/halo.tgz" -C "$SHIP" . || { log "pack failed"; exit 1; }
log "shipping $(du -sh "$PACK/halo.tgz" | cut -f1) tarball: rows $(wc -l < "$SHIP/competition/verilog/data/grpo-r1/train600.jsonl") + $(wc -l < "$SHIP/competition/verilog/data/grpo-r1/pool.jsonl") groups ($ROW_FILES)"

SECRET_ARGS=()
SECRETS=$(mktemp); chmod 600 "$SECRETS"; trap 'rm -f "$SECRETS"' EXIT
if [ "$MODE" != check ]; then
  printf 'HF_TOKEN=%s\n' "$(value HF_GRPO_TOKEN)" > "$SECRETS"; SECRET_ARGS=(--secrets-file "$SECRETS")
fi

PARSE='python -c "
from halo.configs.parser import HaloArgumentParser
from halo.configs.grpo_offline import OfflineGRPOConfig, OfflineGRPOScriptArguments
from halo.configs.script_arguments import ModelArguments
from halo.configs.parallelism_arguments import ParallelismArguments
out = HaloArgumentParser((OfflineGRPOScriptArguments, OfflineGRPOConfig, ModelArguments, ParallelismArguments)).parse_yaml_file(\"'"$CFG"'\")
g = out[1]
print(\"CONFIG_OK\", g.max_completion_length, g.learning_rate, g.gradient_accumulation_steps, g.kl_beta, g.advantage_method, g.loss_type)
"'
case $MODE in
  check) RUN='nvidia-smi; df -h; df -h /dev/shm; free -g; nproc; echo HF_JOB_DISK_GB=${HF_JOB_DISK_GB:-unset};
python -c "import torch, halo; print(\"torch\", torch.__version__, torch.cuda.get_device_name(0), round(torch.cuda.get_device_properties(0).total_memory/2**30), \"GiB\")" && '"$PARSE";;
  train) RUN="$PARSE || exit 1
python scripts/training/grpo/offline.py $CFG --output_dir=\$S/run --enable_efficiency_metrics=true & TP=\$!
up() { for ck in \$S/run/checkpoint-*; do [ -f \$ck/trainer_state.json ] && [ ! -f \$ck/.uploaded ] || continue
  python competition/verilog/upload_verify.py $REPO \$ck --adapter-only --prefix train-$STAMP/\$(basename \$ck) && touch \$ck/.uploaded; done; }
while kill -0 \$TP 2>/dev/null; do sleep 120; up; done
wait \$TP; trc=\$?; up
if [ \$trc -ne 0 ]; then echo TRAIN_FAILED \$trc; exit \$trc; fi
last=\$(ls -d \$S/run/checkpoint-* | sort -t- -k2 -n | tail -1); echo FINAL \$last
python competition/verilog/upload_verify.py $REPO \$last --prefix train-$STAMP/\$(basename \$last) && echo FINAL_UPLOADED train-$STAMP/\$(basename \$last)";;
  measure) RUN="$PARSE && python scripts/training/grpo/offline.py $CFG --output_dir=\$S/run --max_steps=5 --save_strategy=steps --save_steps=5 --save_total_limit=1 --enable_efficiency_metrics=true && du -sh \$S/run/* && python competition/verilog/upload_verify.py $REPO \$S/run --prefix rehearsal/measure-$STAMP --adapter-only";;
esac
JOB='echo "START $(date -u +%H:%M:%S) container up"; set -u; S=/tmp/s; mkdir -p $S/hf $S/tmp; export HF_HOME=$S/hf HF_DATASETS_CACHE=$S/hf/datasets TMPDIR=$S/tmp HALO_DATA_ROOT=$S;
tar -xzf /code/halo.tgz -C /workspace && cd /workspace || { echo "JOB_EXIT 90"; exit 90; }
echo "UNPACKED $(date -u +%H:%M:%S)"
(while true; do nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader | sed "s/^/SMI /"; df -h $S | tail -1 | sed "s/^/DISK /"; sleep 30; done) & SMI=$!
'"$RUN"'
rc=$?; kill $SMI 2>/dev/null; echo "JOB_EXIT $rc"; exit $rc'
MIN=$(echo "$TO" | awk '/h$/{print $0*60; next} /m$/{print $0+0; next} /d$/{print $0*1440; next} {print $0/60}')
log "submitting $MODE, timeout $TO = $MIN min (H200 \$5/h: worst case \$$(awk -v m="$MIN" 'BEGIN{printf "%.2f", m/60*5}'))"
SUBMIT=$(HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs run --flavor h200 --timeout "$TO" --detach --name "halo-grpo-$MODE" \
  ${SECRET_ARGS[@]+"${SECRET_ARGS[@]}"} -v "$PACK:/code" -- "$IMAGE" bash -lc "$JOB" 2>>"$OUT/runner.log")
ID=$(printf '%s\n' "$SUBMIT" | sed -n 's/^id=\([^ ]*\).*/\1/p' | head -1)
rm -f "$SECRETS"
[ -n "$ID" ] || { log "submit failed: $SUBMIT (see runner.log)"; exit 1; }
log "job $ID"
echo "$ID" > "$OUT/job.id"
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs -f "$ID" > "$OUT/job.log" 2>&1
for i in $(seq 1 60); do
  HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs inspect "$ID" > "$OUT/inspect.txt" 2>&1
  grep -qE 'COMPLETED|ERROR|CANCELED|DELETED' "$OUT/inspect.txt" && break
  sleep 30
done
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs "$ID" > "$OUT/job.log" 2>&1   # refetch whole: -f can end early
RC=$(grep -h '^JOB_EXIT' "$OUT/job.log" | tail -1 | awk '{print $2}')
log "finished: JOB_EXIT ${RC:-none} $(grep -h '^VERIFY\|^CONFIG_OK' "$OUT/job.log" | tr '\n' ' ')"
[ "${RC:-1}" = 0 ]
