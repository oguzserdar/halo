(
  set -eu
  cd "$HOME/Documents/halo-entry/wt/chip-merge/competition/verilog"
  export PYTHONDONTWRITEBYTECODE=1

  watchdog="$HOME/Documents/halo-entry/chip/memguard.py"
  archive=items/retired-0b63d4ba
  hold=$(mktemp -d "$HOME/Documents/halo-entry/chip/pre-regen-e771c96c.XXXXXX")
  printf 'Preserved live sets go in %s\n' "$hold"
  mkdir "$hold/scratch"
  export TMPDIR="$hold/scratch"

  guard() {
    local minutes="$1"
    shift
    MEMGUARD_MAX_MINUTES="$minutes" MEMGUARD_MIN_FREE_GB=10 \
    MEMGUARD_DISK_PATHS="/:$PWD:$hold:$TMPDIR" MEMGUARD_MAX_BLIND=3 \
      python3 -B "$watchdog" 4 "$@"
  }

  guard 1 python3 -B -c '
import hashlib, os, sys
from pathlib import Path
dest = Path(sys.argv[1])
items = Path("items")
expected = {
    "dev-seed3": "4b2daba144a271399fec20a3872be6a57e39278186f78ec6ca1011cd90908c88",
    "eval-seed2": "36b4bf1130b727cdaa36387ef7834b216b7c22c77516eb12764e84f162a4a4ac",
}
sources = [items / name for name in ("train-seed1", "dev-seed3", "eval-seed2")]
for p in sources:
    if not p.is_dir() or p.is_symlink() or os.path.lexists(dest / p.name):
        sys.exit(f"unexpected source or occupied destination for {p}")
    if p.stat().st_dev != dest.stat().st_dev:
        sys.exit(f"preservation would cross filesystems for {p}")
if (sources[0] / "manifest.jsonl").exists() or sum(p.is_dir() for p in sources[0].iterdir()) != 133:
    sys.exit("train-seed1 is no longer the reviewed incomplete 133-item folder")
for name, digest in expected.items():
    live = items / name / "manifest.jsonl"
    retired = items / "retired-0b63d4ba" / (name + ".manifest.jsonl")
    if any(hashlib.sha256(p.read_bytes()).hexdigest() != digest for p in (live, retired)):
        sys.exit(f"manifest differs for {name}")
for p in sources:
    p.rename(dest / p.name)
    print(dest / p.name, flush=True)
' "$hold"
  gen() {
    local minutes="$1"
    shift
    guard "$minutes" python3 -B generate.py --workers 4 --item-timeout 300 "$@"
  }

  gen 45 --split train --seed 1 --n 600 --out items/train-seed1 \
    --exclude-manifest "$archive/eval-seed2.manifest.jsonl" \
    --exclude-manifest "$archive/dev-seed3.manifest.jsonl"

  gen 30 --split dev --seed 3 --n 213 --out items/dev-0b63d4ba \
    --from-manifest data/dev-source.manifest.jsonl

  gen 30 --split eval --seed 5 --n 200 --out items/eval-seed5 \
    --exclude-manifest "$archive/eval-seed2.manifest.jsonl" \
    --exclude-manifest "$archive/dev-seed3.manifest.jsonl" \
    --exclude-manifest data/dev-source.manifest.jsonl

  gen 20 --split val --seed 4 --n 100 --out items/val-seed4

  guard 600 python3 -B regenerate.py --sets isolation_sets.json --items items \
    --workers 2 --max-passes 5 --report data/isolation-report.json
  guard 120 python3 -B isolation.py --sets isolation_sets.json --items items \
    --workers 2 --report data/isolation-report.json
  guard 2 python3 -B -m eval.paid_requests --isolation-report data/isolation-report.json
)
