"""Can the eval's scorer run its bundled Icarus inside the eval image, halo:vllm-0.32.0? (8 Dec.) CPU only, 2 cores, 10-minute cap (about $0.03). Mounts the staged tree's competition/verilog (exported
without .git), prints OS + glibc, runs score.require_simulator(), scores three published answers that passed locally
and one that failed, and runs eval.run_eval --check-only with the official arguments.
    VERILOG_EXPORT=<export>/competition/verilog ~/.modal-venv/bin/python modal_vllm_icarus.py"""
import os

import modal

SRC = os.environ["VERILOG_EXPORT"]  # competition/verilog exported without .git (git archive)
image = modal.Image.from_registry("public.ecr.aws/whitecircle/halo:vllm-0.32.0").entrypoint([]).add_local_dir(
    SRC, "/verilog", ignore=["**/__pycache__/**"])
app = modal.App.lookup("halo-chip-vllm-icarus", create_if_missing=True)

SCRIPT = r'''
cat /etc/os-release | head -2; ldd --version | head -1; python3 --version; which iverilog vvp || echo "no icarus on PATH"
cd /verilog && python3 - <<'PY'
import json, score
score.require_simulator(); print("tool_versions", json.dumps(score.tool_versions()))
rows = [json.loads(l) for l in open("results/answers/base-dev-s1234.jsonl")]
want = {"pass": 3, "fail": 1}; got = []
for r in rows:
    if not r.get("content") or r.get("finish_reason") == "length": continue
    v = score.score(r["task_dir"], r["content"])
    k = "pass" if v.get("reward") == 1.0 else "fail"
    if want[k] > 0:
        want[k] -= 1; got.append((r["task"], k, v.get("status")))
    if not any(want.values()): break
print("scored", got)
PY
python3 -m eval.run_eval --model nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16 --model-revision a9904d24bcc1d289a1950fa9d2b978c47cf903b9 --tasks items/eval-seed5 --seed 1234 --n 1 --thinking on --temperature 1.0 --top-p 0.95 --max-tokens 32768 --max-requests 200 --used-for official --check-only 2>&1 | tail -2
'''


def main():
    sb = modal.Sandbox.create("bash", "-c", SCRIPT, app=app, image=image, cpu=2.0, memory=4096, timeout=10 * 60)
    sb.wait()
    print(sb.stdout.read()[-6000:]); print("--- stderr ---"); print(sb.stderr.read()[-3000:]); print("exit", sb.returncode)


if __name__ == "__main__":
    main()
