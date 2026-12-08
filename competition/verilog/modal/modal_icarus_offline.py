"""Can the Verilog scorer run in the stock Halo image from the bundled Icarus, with nothing installed at run time?

`~/.modal-venv/bin/modal run modal_icarus_offline.py`  (CPU only, 4 cores, 20-minute cap)

apt, dpkg, pip and uv are made unusable first, every uploaded file loses its executable bit (a checkout may drop it),
and no Icarus is on PATH. Then: preflight, bench check, planted controls, generator on both splits, unit tests.
"""

import os
import subprocess
from pathlib import Path

import modal
from paid_preflight import verify_isolation

SRC = Path.home() / "Documents/halo-entry/halo-private/competition/verilog"
IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
image = modal.Image.from_registry(IMAGE).add_local_dir(
    SRC, "/upload", ignore=["**/__pycache__/**", "**/.ruff_cache/**", "**/.DS_Store"]
)
app = modal.App("halo-icarus-offline", image=image.add_local_python_source("paid_preflight"))

SCRIPT = r"""
set -uo pipefail
echo "== block installers"
for b in apt apt-get apt-cache dpkg pip pip3 uv conda; do for p in $(which -a $b 2>/dev/null); do chmod 000 "$p"; done; done
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
apt-get update >/dev/null 2>&1 && echo "APT STILL WORKS" || echo "apt blocked"
pip install six >/dev/null 2>&1 && echo "PIP STILL WORKS" || echo "pip blocked"
PIPDIR=$(python3 -c "import os, pip; print(os.path.dirname(pip.__file__))" 2>/dev/null) && chmod -R 000 "$PIPDIR"
python3 -m pip install langdetect >/dev/null 2>&1 && echo "PIP MODULE STILL INSTALLS" || echo "python -m pip blocked"
python3 -c "import langdetect" 2>/dev/null && echo "langdetect present" || echo "langdetect absent (install really failed)"
which iverilog vvp && echo "ICARUS ON PATH" || echo "no icarus on PATH"
echo "== checkout without executable bits"
cp -r /upload /tmp/v && find /tmp/v -type f -exec chmod a-x {} + && cd /tmp/v
find . -type f -perm -u+x | wc -l
echo "== preflight"
python3 -c "import score; score.require_simulator(); print(score.tool_versions())" || exit 1
echo "== bench check"; python3 gen_bench.py --check || exit 1
echo "== controls"; python3 tests/run_controls.py | tail -2 || exit 1
echo "== generator"
python3 generate.py --split eval --seed 1234 --n 70 --out /tmp/eval1234 || exit 1
python3 generate.py --split train --seed 1 --n 70 --out /tmp/train1 || exit 1
python3 overlap.py /tmp/train1 /tmp/eval1234 | head -1
echo "== unit tests"; python3 -m unittest discover -s tests 2>&1 | tail -4
echo "== lm_eval in image?"; python3 -c "import lm_eval; print('lm_eval', lm_eval.__version__)" 2>&1 | tail -1
python3 -c "import pyarrow; print('pyarrow', pyarrow.__version__)" 2>&1 | tail -1
"""


@app.function(cpu=4.0, memory=8192, timeout=20 * 60)
def check() -> str:
    run = subprocess.run(["bash", "-c", SCRIPT], capture_output=True, text=True)
    return run.stdout[-12000:] + "\n--- stderr ---\n" + run.stderr[-4000:] + f"\nexit {run.returncode}\n"


@app.local_entrypoint()
def main() -> None:
    # Nothing is created on Modal unless the reviewed checkout's isolation report passes for every registered set.
    verify_isolation(Path(os.environ["VERILOG_DIR"]))
    out = check.remote()
    path = Path(__file__).parent / "icarus-build" / "offline-test.txt"
    path.write_text(out)
    print(out)
