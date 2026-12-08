"""Build a relocatable Icarus Verilog 13.0 inside the public Halo image and bring it back as a tarball.

`~/.modal-venv/bin/modal run modal_icarus_build.py`  (CPU only, 8 cores, 20-minute cap)

The build tools are installed only in this build container. The result is stripped, its shared-library needs are
listed with ldd (each must already be in the image), and the v13_0 source tarball is fetched beside it for the GPL.
"""

import os
import subprocess
from pathlib import Path

import modal
from paid_preflight import verify_isolation

IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
app = modal.App("halo-icarus-build",
                image=modal.Image.from_registry(IMAGE).add_local_python_source("paid_preflight"))

SCRIPT = r"""
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git autoconf gperf flex bison make g++ curl file >/dev/null
# Record which libraries the image has before the build tools came in: the bundle may only need those.
git clone -q --depth 1 --branch v13_0 https://github.com/steveicarus/iverilog /tmp/iv
cd /tmp/iv && git log --oneline -1
sh autoconf.sh >/dev/null 2>&1
./configure -q --prefix=/opt/icarus  >/dev/null
make -s -j8 >/dev/null 2>&1
make -s install >/dev/null 2>&1
cd /opt/icarus
find . -type f \( -perm -u+x -o -name '*.vpi' -o -name '*.tgt' -o -name '*.so*' \) -exec strip --strip-unneeded {} + 2>/dev/null || true
rm -rf share include lib/pkgconfig
echo "--- files"; find . -type f -printf '%s %p\n' | sort -n | tail -40
echo "--- symlinks"; find . -type l
echo "--- ldd"; for f in $(find . -type f); do if file "$f" | grep -q ELF; then ldd "$f" | awk '{print $1, $3}'; fi; done | sort -u
echo "--- libs the bundle needs that the image may lack"; for f in $(find . -type f); do if file "$f" | grep -q ELF; then ldd "$f" | grep "not found" || true; fi; done
cp /tmp/iv/COPYING /opt/icarus/COPYING
curl -sL -o /opt/icarus/iverilog-v13_0-source.tar.gz https://github.com/steveicarus/iverilog/archive/refs/tags/v13_0.tar.gz
sha256sum /opt/icarus/iverilog-v13_0-source.tar.gz
du -sh /opt/icarus
tar -C /opt -czf /tmp/icarus.tgz icarus
ls -l /tmp/icarus.tgz
"""


@app.function(cpu=8.0, memory=8192, timeout=20 * 60)
def build() -> tuple[str, bytes]:
    run = subprocess.run(["bash", "-c", SCRIPT], capture_output=True, text=True)
    log = run.stdout + "\n--- stderr ---\n" + run.stderr[-4000:] + f"\nexit {run.returncode}\n"
    data = Path("/tmp/icarus.tgz").read_bytes() if run.returncode == 0 else b""
    return log, data


@app.local_entrypoint()
def main() -> None:
    # Nothing is created on Modal unless the reviewed checkout's isolation report passes for every registered set.
    verify_isolation(Path(os.environ["VERILOG_DIR"]))
    log, data = build.remote()
    out = Path(__file__).parent / "icarus-build"
    out.mkdir(exist_ok=True)
    (out / "build.log").write_text(log)
    if data:
        (out / "icarus.tgz").write_bytes(data)
    print(log[-5000:])
