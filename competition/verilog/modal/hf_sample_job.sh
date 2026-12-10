#!/bin/bash
# Sample a public Hub model for GRPO training data on Hugging Face Jobs with STOCK vLLM 0.32.0 (owner, 9 Dec: Brev
# boxes failed to build and the Halo ECR image pull is rate-limited; evals stay on Modal). Runs chip/sample_job.py
# unchanged on the esrc-r2 checkout (official export plus items-pool), uploads the output folder to the save repo
# under samples/<stamp>/, verifies sizes, fetches it here. Tokens never printed, never in argv.
#   hf_sample_job.sh <plan.json> <public hub model> <timeout> [flavor, default h200x2]
set -uo pipefail
export LC_ALL=C
PLAN=${1:?plan}; HUB=${2:?public hub model}; TO=${3:?timeout}; FLAVOR=${4:-h200x2}
REPO=${SAVE_REPO:-oguzserdar/halo-grpo-r1}
IMAGE=vllm/vllm-openai:v0.32.0
X=${SAMPLE_SRC:-/tmp/esrc-r2/verilog}
C=~/Documents/halo-entry/chip
ENVF=~/Documents/halo-entry/halo-private/.env
STAMP=$(date +%Y%m%d-%H%M%S)
OUT=$C/hfjobs-results/sample-$STAMP; mkdir -p "$OUT"
log() { echo "$(date +%H:%M:%S) $*" | tee -a "$OUT/runner.log"; }
value() { grep "^$1=" "$ENVF" | head -1 | cut -d= -f2- | tr -d "\"'"; }
for k in HF_JOBS_TOKEN HF_GRPO_TOKEN; do grep -q "^$k=" "$ENVF" || { echo "$k missing"; exit 2; }; done
test -f "$X/score.py" || { echo "checkout missing at $X"; exit 2; }
PACK=$(mktemp -d); STAGE=$(mktemp -d)
mkdir -p "$STAGE/job" && cp "$C/sample_job.py" "$C/paid_preflight.py" "$STAGE/job/" && cp "$PLAN" "$STAGE/job/plan.json"
COPYFILE_DISABLE=1 tar --no-mac-metadata -czf "$PACK/verilog.tgz" -C "$X" --exclude="__pycache__" --exclude="._*" . && COPYFILE_DISABLE=1 tar --no-mac-metadata -czf "$PACK/job.tgz" -C "$STAGE" job || { echo "pack failed"; exit 2; }
SECRETS=$(mktemp); chmod 600 "$SECRETS"; trap ': > "$SECRETS"' EXIT
printf 'HF_TOKEN=%s\n' "$(value HF_GRPO_TOKEN)" > "$SECRETS"
TOS=$(echo "$TO" | awk '/h$/{print $0*3600; next} /m$/{print $0*60; next} {print $0+0}')
JOB='echo "START $(date -u +%H:%M:%S)"; set -u; mkdir -p /verilog /job /g && tar -xzf /code/verilog.tgz -C /verilog && tar -xzf /code/job.tgz -C / || { echo "JOB_EXIT 90"; exit 90; }
command -v git > /dev/null || { apt-get update -qq > /dev/null && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git > /dev/null; } || { echo "JOB_EXIT 92"; exit 92; }; git --version; which python3 vllm; python3 -c "import vllm; print(\"VLLM\", vllm.__version__)"
python3 -c "
from huggingface_hub import snapshot_download
snapshot_download(\"'"$HUB"'\", local_dir=\"/g/r1\")
" || { echo "JOB_EXIT 91"; exit 91; }
ls -la /g/r1 | head -30; echo "DOWNLOADED $(date -u +%H:%M:%S)"
cd /verilog && python3 -u /job/sample_job.py /tmp/out /job/plan.json $(( $(date +%s) + '"$TOS"' - 600 )); rc=$?
python3 -c "
import os
from huggingface_hub import HfApi
api = HfApi(); p = \"samples/'"$STAMP"'\"
api.upload_folder(repo_id=\"'"$REPO"'\", folder_path=\"/tmp/out\", path_in_repo=p)
remote = {f.path: f.size for f in api.list_repo_tree(\"'"$REPO"'\", path_in_repo=p, recursive=True) if getattr(f, \"size\", None) is not None}
local = {p + \"/\" + f: os.path.getsize(os.path.join(\"/tmp/out\", f)) for f in os.listdir(\"/tmp/out\")}
print(\"SAMPLE_UPLOAD\", \"OK\" if all(remote.get(k) == v for k, v in local.items()) else \"BAD\", len(local))
"
echo "JOB_EXIT $rc"; exit $rc'
log "submitting sampling of $HUB, $FLAVOR, timeout $TO, plan $PLAN"
SUBMIT=$(HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs run --flavor "$FLAVOR" --timeout "$TO" --detach --name halo-sample \
  --secrets-file "$SECRETS" -v "$PACK:/code" -- "$IMAGE" bash -lc "$JOB" 2>>"$OUT/runner.log")
ID=$(printf '%s\n' "$SUBMIT" | sed -n 's/^id=\([^ ]*\).*/\1/p' | head -1)
: > "$SECRETS"
[ -n "$ID" ] || { log "submit failed: $SUBMIT"; exit 1; }
log "job $ID"; echo "$ID" > "$OUT/job.id"
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs -f "$ID" > /dev/null 2>&1
for i in $(seq 1 120); do
  HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs inspect "$ID" > "$OUT/inspect.txt" 2>&1
  grep -qE 'COMPLETED|ERROR|CANCELED|DELETED' "$OUT/inspect.txt" && break; sleep 30
done
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs "$ID" > "$OUT/job.log" 2>&1
RC=$(grep -h '^JOB_EXIT' "$OUT/job.log" | tail -1 | awk '{print $2}')
log "finished: JOB_EXIT ${RC:-none} $(grep -h '^SAMPLE_UPLOAD' "$OUT/job.log")"
if grep -q '^SAMPLE_UPLOAD OK' "$OUT/job.log"; then
  HF_TOKEN="$(value HF_GRPO_TOKEN)" hf download "$REPO" --include "samples/$STAMP/*" --local-dir "$OUT/fetched" > /dev/null 2>&1 \
    && log "fetched: $(ls "$OUT/fetched/samples/$STAMP" | tr '\n' ' ')"
fi
[ "${RC:-1}" = 0 ]
