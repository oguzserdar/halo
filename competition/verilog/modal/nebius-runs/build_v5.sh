#!/bin/bash
# Build the v5 rows (owner, 6 Dec): Lightning's own passing traces (step F + Nebius, up to 2 shortest per question),
# every repair row, gpt-oss only on questions Lightning never passed (1 each); per task set, then merged; then every
# row re-scored locally (verify_row_passes). No spend. Run after extra4 and the gpt-oss fallback.
set -euo pipefail
CHIP=~/Documents/halo-entry/chip
V=~/Documents/halo-entry/wt/chip-merge/competition/verilog
PY=~/Documents/halo-entry/venv-tok/bin/python
TOK=~/Documents/halo-entry/lightning-tokenizer/tokenizer.json
REV=a9904d24bcc1d289a1950fa9d2b978c47cf903b9
T=$V/data/train
cd "$V"

# 1. The sources inside the export (data/train is gitignored for these large files; the plan pins their sha256).
copy() {  # from-dir file to-dir: the copies and a SOURCES.sha256 naming them as the gate's paths do
  mkdir -p "$T/$3"
  cp "$CHIP/nebius/$1/$2" "$T/$3/$2"
  cp "$CHIP/nebius/$1/$2.settings.json" "$T/$3/$2.settings.json"
  (cd "$V" && shasum -a 256 "data/train/$3/$2" "data/train/$3/$2.settings.json" > "$T/$3/SOURCES.sha256")
  echo "# $2: copied from chip/nebius/$1 (the sampler's export). Not in git (large): copy it again and check its sha256." >> "$T/$3/SOURCES.sha256"
}
copy lightning-train600-n4 accepted.jsonl nebius-lightning-train600-n4
copy lightning-train600-extra4 accepted.jsonl nebius-lightning-train600-extra4
copy lightning-pool720-n4 accepted.jsonl nebius-lightning-pool720-n4
copy lightning-pool720-extra4 accepted.jsonl nebius-lightning-pool720-extra4
copy gptoss-pool-final-n2 openai_gpt-oss-120b.jsonl gptoss-pool-final-n2
# Its run summary too: the builder reads it to see the run ended, and it names the 4 slots paid but never answered.
cp "$CHIP/nebius/gptoss-pool-final-n2/summary.json" "$T/gptoss-pool-final-n2/summary.json"
(cd "$V" && shasum -a 256 data/train/gptoss-pool-final-n2/summary.json >> "$T/gptoss-pool-final-n2/SOURCES.sha256")

# 2. The final zero-pass lists after both rounds, one per set, and their union for the gpt-oss check.
python3 "$CHIP/select_unsolved.py" --tasks items/train-seed1 \
  --stepf-manifest "$T/sft_thinking_v3full_manifest.json" --stepf-completions "$T/base-think-full600/base_think_full600.jsonl" \
  --nebius-verdicts "$CHIP/nebius/lightning-train600-n4/lightning.jsonl.verdicts.jsonl" \
  --nebius-verdicts "$CHIP/nebius/lightning-train600-extra4/lightning.jsonl.verdicts.jsonl" \
  --out "$CHIP/nebius/unsolved-train600-final.json"
test -f "$CHIP/nebius/unsolved-pool720-final.json"  # written by gptoss-pool.sh from both pool rounds
python3 -c "
import json
a = json.load(open('$CHIP/nebius/unsolved-train600-final.json'))['tasks']
b = json.load(open('$CHIP/nebius/unsolved-pool720-final.json'))['tasks']
json.dump({'tasks': sorted(set(a) | set(b)), 'from': ['unsolved-train600-final.json', 'unsolved-pool720-final.json']},
          open('$T/v5_unsolved_final.json', 'w'), indent=1)"

# 3. One part per task set.
$PY build_sft_rows.py --tasks items/train-seed1 --thinking on --model-revision $REV --nebius-tokenizer $TOK \
  --completions data/train/base-think-full600/base_think_full600.jsonl \
  --completions data/train/nebius-lightning-train600-n4/accepted.jsonl \
  --completions data/train/nebius-lightning-train600-extra4/accepted.jsonl \
  --teacher-completions data/train/gptoss-think-hard158x2/openai_gpt-oss-120b.jsonl \
  --per-prompt-cap 2 --repair-failed --teacher-only-unsolved \
  --out data/train/v5_part_train600.jsonl --manifest data/train/v5_part_train600_manifest.json
$PY build_sft_rows.py --tasks items-pool/train-seed11 --thinking on --model-revision $REV --nebius-tokenizer $TOK \
  --completions data/train/nebius-lightning-pool720-n4/accepted.jsonl \
  --completions data/train/nebius-lightning-pool720-extra4/accepted.jsonl \
  --teacher-completions data/train/gptoss-pool-final-n2/openai_gpt-oss-120b.jsonl \
  --per-prompt-cap 2 --repair-failed --teacher-only-unsolved \
  --allow-partial \
  --out data/train/v5_part_pool720.jsonl --manifest data/train/v5_part_pool720_manifest.json

# 4. Merge, each part with its own isolation report.
$PY merge_sft_parts.py \
  --part data/train/v5_part_train600.jsonl data/train/v5_part_train600_manifest.json data/isolation-report.json \
  --part data/train/v5_part_pool720.jsonl data/train/v5_part_pool720_manifest.json data/isolation-report-pool.json \
  --out data/train/lightning_sft_thinking_v5.jsonl --manifest data/train/sft_thinking_v5_manifest.json

# 5. Every row's own answer re-scored, with the v5 caps and the gpt-oss check.
$PY verify_row_passes.py --rows data/train/lightning_sft_thinking_v5.jsonl \
  --manifest data/train/sft_thinking_v5_manifest.json --out data/train/sft_thinking_v5_row_passes.json \
  --max-base-per-question 2 --max-teacher-per-question 1 \
  --teacher-model openai/gpt-oss-120b --teacher-tasks data/train/v5_unsolved_final.json
echo "build done"
