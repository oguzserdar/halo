#!/bin/bash
# Frozen-settings eval of a trained checkpoint on Hugging Face Jobs, h200x2 (owner, 9 Dec).
#   hf_eval_job.sh <checkpoint path in the save repo> dev|official <timeout>
# Runs our proven chip/sample_job.py unchanged (vLLM 0.32.0, tensor parallel 2, the release tokenizer, the
# reasoning-off template probe) on the official-eval code export (export-official-0e689b53), with a plan identical to
# the Modal plans (evals8 dev, evals7 official) except the served folder: thinking on, 32,768 max tokens, temperature
# 1.0, top_p 0.95, n 1; dev seed 1234 (213 tasks), official seeds 1234, 2234, 3234 (200 tasks each). The checkpoint
# is downloaded from the private save repo inside the job; the answers and report are uploaded back under
# evals/<stamp>/ and verified, then fetched here. Tokens as in hf_grpo_job.sh: never printed, never in argv.
set -uo pipefail
export LC_ALL=C
CKPT=${1:?checkpoint path in the repo, e.g. train-<stamp>/checkpoint-138}; SET=${2:?dev|official}; TO=${3:?timeout}
REPO=oguzserdar/halo-grpo-r1
IMAGE=public.ecr.aws/whitecircle/halo:vllm-0.32.0
X=/tmp/export-official-0e689b53/competition/verilog
C=~/Documents/halo-entry/chip
ENVF=~/Documents/halo-entry/halo-private/.env
STAMP=$(date +%Y%m%d-%H%M%S)
OUT=$C/hfjobs-results/eval-$SET-$STAMP; mkdir -p "$OUT"
log() { echo "$(date +%H:%M:%S) $*" | tee -a "$OUT/runner.log"; }
value() { grep "^$1=" "$ENVF" | head -1 | cut -d= -f2- | tr -d "\"'"; }
for k in HF_JOBS_TOKEN HF_GRPO_TOKEN; do grep -q "^$k=" "$ENVF" || { echo "$k missing"; exit 2; }; done
test -f "$X/score.py" || { echo "official export missing at $X"; exit 2; }
MODEL=/g/$CKPT
case $SET in
  dev) TASKS=items/dev-0b63d4ba; REQ=213; SEEDS="1234"; MML=36434;;
  official) TASKS=items/eval-seed5; REQ=200; SEEDS="1234 2234 3234"; MML=35966;;
  *) echo "set?"; exit 2;;
esac
PACK=$(mktemp -d)
python3 - "$PACK/plan.json" "$MODEL" "$TASKS" "$REQ" "$MML" $SEEDS <<'EOF'
import json, sys
path, model, tasks, req, mml, *seeds = sys.argv[1:]
tag = "dev" if "dev" in tasks else "official"
steps = [[f"sft-{tag}-s{s}", "sample", ["--model-revision", model, "--tasks", tasks, "--n", "1", "--seed", s,
          "--thinking", "on", "--temperature", "1.0", "--top-p", "0.95", "--stop-file", f"{{out}}/sft-{tag}-s{s}.stop",
          "--max-tokens", "32768", "--max-requests", req, "--out", f"{{out}}/sft-{tag}-s{s}.jsonl"]] for s in seeds]
json.dump({"serve": {"model": model, "revision": model, "served_name": "lightning-sft"}, "steps": steps,
           "max_model_len": int(mml), "stop_if_length_share": {"after": 40, "share": 0.25}}, open(path, "w"), indent=1)
EOF
mkdir -p "$PACK/job" && cp "$C/sample_job.py" "$C/paid_preflight.py" "$PACK/job/" && mv "$PACK/plan.json" "$PACK/job/"
tar -czf "$PACK/verilog.tgz" -C "$X" --exclude='__pycache__' . && tar -czf "$PACK/job.tgz" -C "$PACK" job && rm -r "$PACK/job"
SECRETS=$(mktemp); chmod 600 "$SECRETS"; trap 'rm -f "$SECRETS"' EXIT
printf 'HF_TOKEN=%s\n' "$(value HF_GRPO_TOKEN)" > "$SECRETS"
TOS=$(echo "$TO" | awk '/h$/{print $0*3600; next} /m$/{print $0*60; next} {print $0+0}')
JOB='echo "START $(date -u +%H:%M:%S)"; set -u; mkdir -p /verilog /job /g && tar -xzf /code/verilog.tgz -C /verilog && tar -xzf /code/job.tgz -C / || { echo "JOB_EXIT 90"; exit 90; }
python3 -c "
from huggingface_hub import snapshot_download
snapshot_download(\"'"$REPO"'\", allow_patterns=[\"'"$CKPT"'/*\"], ignore_patterns=[\"'"$CKPT"'/resume_adapter/*\"], local_dir=\"/g\")
" || { echo "JOB_EXIT 91"; exit 91; }
ls -la '"$MODEL"' | head -30; echo "DOWNLOADED $(date -u +%H:%M:%S)"
cd /verilog && /usr/bin/python3 -u /job/sample_job.py /tmp/out /job/plan.json $(( $(date +%s) + '"$TOS"' - 600 )); rc=$?
python3 -c "
import os
from huggingface_hub import HfApi
api = HfApi(); p = \"evals/'"$STAMP"'\"
api.upload_folder(repo_id=\"'"$REPO"'\", folder_path=\"/tmp/out\", path_in_repo=p)
remote = {f.path: f.size for f in api.list_repo_tree(\"'"$REPO"'\", path_in_repo=p, recursive=True) if getattr(f, \"size\", None) is not None}
local = {p + \"/\" + f: os.path.getsize(os.path.join(\"/tmp/out\", f)) for f in os.listdir(\"/tmp/out\")}
print(\"EVAL_UPLOAD\", \"OK\" if all(remote.get(k) == v for k, v in local.items()) else \"BAD\", len(local))
"
echo "JOB_EXIT $rc"; exit $rc'
log "submitting $SET eval of $CKPT, h200x2, timeout $TO (\$10/h: worst case \$$(awk -v s="$TOS" 'BEGIN{printf "%.2f", s/3600*10}'))"
SUBMIT=$(HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs run --flavor h200x2 --timeout "$TO" --detach --name "halo-eval-$SET" \
  --secrets-file "$SECRETS" -v "$PACK:/code" -- "$IMAGE" bash -lc "$JOB" 2>>"$OUT/runner.log")
ID=$(printf '%s\n' "$SUBMIT" | sed -n 's/^id=\([^ ]*\).*/\1/p' | head -1)
rm -f "$SECRETS"
[ -n "$ID" ] || { log "submit failed: $SUBMIT"; exit 1; }
log "job $ID"; echo "$ID" > "$OUT/job.id"
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs -f "$ID" > /dev/null 2>&1
for i in $(seq 1 60); do
  HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs inspect "$ID" > "$OUT/inspect.txt" 2>&1
  grep -qE 'COMPLETED|ERROR|CANCELED|DELETED' "$OUT/inspect.txt" && break; sleep 30
done
HF_TOKEN="$(value HF_JOBS_TOKEN)" hf jobs logs "$ID" > "$OUT/job.log" 2>&1
RC=$(grep -h '^JOB_EXIT' "$OUT/job.log" | tail -1 | awk '{print $2}')
log "finished: JOB_EXIT ${RC:-none} $(grep -h '^EVAL_UPLOAD' "$OUT/job.log")"
if grep -q '^EVAL_UPLOAD OK' "$OUT/job.log"; then
  HF_TOKEN="$(value HF_GRPO_TOKEN)" hf download "$REPO" --include "evals/$STAMP/*" --local-dir "$OUT/fetched" > /dev/null 2>&1 \
    && log "answers fetched: $(ls "$OUT/fetched/evals/$STAMP" | tr '\n' ' ')"
fi
[ "${RC:-1}" = 0 ]
