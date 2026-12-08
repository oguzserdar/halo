#!/bin/sh
# Every local check, in order. Set HALO_CHECKOUT to a Halo clone (commit 80c3e90) to add the Halo checks.
set -e
cd "$(dirname "$0")"
runs_log_before=$(cksum < eval/RUNS.jsonl)
python3 -c 'from score import require_simulator; require_simulator()'
iverilog -V 2>&1 | head -1
python3 gen_bench.py --check
python3 tests/run_controls.py
python3 -m unittest discover -s tests
python3 fixtures/make_fixture.py
python3 build_offline_grpo.py --allow-fixture --completions fixtures/fixture_completions.jsonl \
  --out fixtures/FIXTURE_offline_grpo.jsonl --manifest fixtures/FIXTURE_manifest.json
python3 build_sft_rows.py --allow-fixture --completions fixtures/fixture_completions.jsonl \
  --out fixtures/FIXTURE_sft.jsonl --manifest fixtures/FIXTURE_sft_manifest.json
if [ -n "$HALO_CHECKOUT" ]; then
  python3 tests/check_config_keys.py "$HALO_CHECKOUT" 80c3e90
  python3 validate_halo_rows.py fixtures/FIXTURE_offline_grpo.jsonl --halo-checkout "$HALO_CHECKOUT"
else
  echo "HALO_CHECKOUT not set: config-key check and Halo renderer check skipped"
fi
if [ -f .private/leak_patterns.txt ]; then python3 tests/leak_grep.py; fi
if [ "$(cksum < eval/RUNS.jsonl)" != "$runs_log_before" ]; then echo "a check wrote to eval/RUNS.jsonl"; exit 1; fi
echo "ALL LOCAL CHECKS PASSED"
