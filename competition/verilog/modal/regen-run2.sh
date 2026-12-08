set -eu
cd ~/Documents/halo-entry/wt/chip-merge/competition/verilog
export PYTHONDONTWRITEBYTECODE=1 TMPDIR=~/Documents/halo-entry/chip/pre-regen-e771c96c.6gqqjA/scratch
guard() { m="$1"; shift; MEMGUARD_MAX_MINUTES="$m" MEMGUARD_MIN_FREE_GB=10 MEMGUARD_DISK_PATHS="/:~/Documents/halo-entry/wt/chip-merge/competition/verilog:~/Documents/halo-entry/chip/pre-regen-e771c96c.6gqqjA:~/Documents/halo-entry/chip/pre-regen-e771c96c.6gqqjA/scratch" MEMGUARD_MAX_BLIND=3 python3 -B ~/Documents/halo-entry/chip/memguard.py 4 "$@"; }
guard 600 python3 -B regenerate.py --sets isolation_sets.json --items items --workers 2 --max-passes 5 --report data/isolation-report.json
guard 120 python3 -B isolation.py --sets isolation_sets.json --items items --workers 2 --report data/isolation-report.json
