"""A sampling job inside the sandbox: check the mounted checkout, serve Lightning (the release or a trained export) with
vLLM, check the reasoning-off template, run every plan step.

Runs on the image's own /usr/bin/python3 (no Modal code inside the container), from the mounted checkout.
Usage: python3 sample_job.py <out-dir> <plan.json> <deadline, epoch seconds>.
Before vLLM starts it refuses an empty plan, a step that does not pin the served revision, and anything the mounted
checkout's own gate refuses (paid_preflight.py: the isolation report for every registered set, each step with
--check-only). It stops itself at the deadline (one clock, started by the launcher when it started) and at the first
failed step. Writes
<out-dir>/report.json after every stage; exits non-zero unless every step succeeded. A plan's "stop_if_length_share"
{"after": N, "share": S} judges each step on the first N answers in the sampler's arrival log: if more than S of them
ended at finish_reason length, the job writes the step's --stop-file, the sampler sends nothing new and writes the
answers in flight, and the job reports stopped_early and exits EARLY_STOP_EXIT: a stop, not a failure.
"""

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from paid_preflight import verify_isolation, verify_steps

MODEL = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"
REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"  # the revision Halo's benchmark rows pin
URL = "http://127.0.0.1:8000"

MAX_CONTEXT = 262144  # config.json max_position_embeddings at REVISION (tokenizer model_max_length too; no sliding window)
LEGACY_MAX_MODEL_LEN, LEGACY_MAX_TOKENS = 20480, 16384  # what a plan without max_model_len is served at, and its limit
EARLY_STOP_EXIT = 3  # the job stopped itself under the plan's stop_if_length_share rule: incomplete, not failed
SAMPLER_STOPPED_EXIT = 3  # eval/sample_completions.py STOPPED_EXIT: its --stop-file stopped it, no request failed
TRAINED_ROOT = "/g/"  # where the training volume is mounted: a trained export is served from under it
SAMPLING = ["--base-url", URL, "--model", MODEL, "--concurrency", "64"]


@dataclass(frozen=True)
class Serve:
    """What vLLM serves. ``model`` is a hub id (pinned by ``revision``) or a trained export's folder under
    TRAINED_ROOT, whose ``revision`` is that folder (what every step records); ``served_name`` is the name requests
    use. A trained export takes the release's tokenizer at its pinned revision."""
    model: str
    revision: str
    served_name: str

    @property
    def trained(self) -> bool:
        return self.model.startswith(TRAINED_ROOT)

    def vllm_args(self) -> list[str]:
        pin = (["--tokenizer", MODEL, "--tokenizer-revision", REVISION] if self.trained
               else ["--revision", self.revision])
        return [self.model, *pin, "--served-model-name", self.served_name]


BASE = Serve(MODEL, REVISION, MODEL)


def load_plan(plan_path: str) -> tuple[Serve, list[tuple[str, list[str]]]]:
    """The plan is a JSON object {"serve": {model, revision, served_name}, "steps": [[label, kind, args], ...]}, or a
    bare step list served as BASE. Kind "sample" runs eval/sample_completions.py with the shared sampling flags,
    "general" runs eval.general_check run. "{out}" in args is the output directory."""
    raw = json.loads(Path(plan_path).read_text())
    serve = BASE if isinstance(raw, list) else Serve(**raw["serve"])
    items = raw if isinstance(raw, list) else raw["steps"]
    if serve.trained and serve.revision != serve.model:
        raise SystemExit(f"a trained export records its folder as its revision: {serve.model}")
    sampling = ["--base-url", URL, "--model", serve.served_name, "--concurrency", "64"]
    commands = {
        "sample": [sys.executable, "eval/sample_completions.py", *sampling],
        "general": [sys.executable, "-m", "eval.general_check", "run", "--model", serve.served_name, "--base-url", URL],
    }
    return serve, [(label, [*commands[kind], *args]) for label, kind, args in items]


PROMPT_TEMPLATE_TOKENS = 64  # a generous bound on the chat template's tokens per message and for the generation prompt
PROMPT_BOUND = r"""
import sys
sys.path.insert(0, ".")
from prompts import task_messages
from tasksets import load_taskset
per = int(sys.argv[2])
print(max(sum(len(m["content"].encode()) for m in msgs) + per * (len(msgs) + 1)
          for msgs in (task_messages(t) for t in load_taskset(sys.argv[1]).tasks)))
"""


def prompt_tokens_bound(checkout: Path, tasks: str) -> int:
    """The most tokens any prompt of the set ``tasks`` can take in ``checkout``: every UTF-8 byte one token, plus
    PROMPT_TEMPLATE_TOKENS per message and for the generation prompt. Computed in the checkout itself."""
    proc = subprocess.Popen([sys.executable, "-c", PROMPT_BOUND, tasks, str(PROMPT_TEMPLATE_TOKENS)], cwd=checkout,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    stdout, stderr = proc.communicate()
    if proc.returncode != 0:
        raise SystemExit(f"the prompt bound of {tasks} could not be computed in {checkout}: {stderr[-500:]}")
    return int(stdout.strip())


def flag(command: list[str], name: str) -> str | None:
    return command[command.index(name) + 1] if name in command else None


def plan_max_model_len(plan_path: str, steps: list[tuple[str, list[str]]], checkout: Path | None = None) -> int:
    """vLLM's --max-model-len for a plan: its "max_model_len" (written by make_eval_plan), or LEGACY_MAX_MODEL_LEN for
    a plan without one whose steps all stay within LEGACY_MAX_TOKENS. SystemExit if it is not an int within
    MAX_CONTEXT above every step's --max-tokens, or, given ``checkout``, below any step's prompt bound (computed there
    from its --tasks) plus its --max-tokens."""
    raw = json.loads(Path(plan_path).read_text())
    longest = max((int(flag(c, "--max-tokens")) for _, c in steps if "--max-tokens" in c), default=0)
    given = raw.get("max_model_len") if isinstance(raw, dict) else None
    if given is None:
        if longest > LEGACY_MAX_TOKENS:
            raise SystemExit(f"a step asks for {longest} tokens: the plan must give max_model_len (prompt plus "
                             f"max_tokens); without it the job serves {LEGACY_MAX_MODEL_LEN}")
        given = LEGACY_MAX_MODEL_LEN
    elif type(given) is not int or not longest < given <= MAX_CONTEXT:
        raise SystemExit(f"max_model_len {given!r} must be an int above the plan's max_tokens {longest} (room for the "
                         f"prompt) and at most Lightning's {MAX_CONTEXT}")
    if checkout is not None:
        verify_context(checkout, steps, given)
    return given


def verify_context(checkout: Path, steps: list[tuple[str, list[str]]], max_model_len: int) -> None:
    """SystemExit unless ``max_model_len`` holds every step's longest prompt bound (computed in ``checkout`` from its
    --tasks) plus its --max-tokens."""
    bounds = {}
    for label, command in steps:
        tasks, tokens = flag(command, "--tasks"), flag(command, "--max-tokens")
        if tasks and tokens:
            bounds.setdefault(tasks, prompt_tokens_bound(checkout, tasks))
            if max_model_len < bounds[tasks] + int(tokens):
                raise SystemExit(f"max_model_len {max_model_len} is below step {label}'s longest prompt bound "
                                 f"{bounds[tasks]} plus its max_tokens {tokens}")


def plan_early_stop(plan_path: str) -> dict | None:
    """The plan's stop_if_length_share rule, or None; SystemExit unless it is {"after": int >= 1, "share": 0 < S < 1}
    and every sample step names its --stop-file and --out."""
    raw = json.loads(Path(plan_path).read_text())
    rule = raw.get("stop_if_length_share") if isinstance(raw, dict) else None
    if rule is None:
        return None
    if not (isinstance(rule, dict) and set(rule) == {"after", "share"} and type(rule["after"]) is int
            and rule["after"] >= 1 and type(rule["share"]) in (int, float) and 0 < rule["share"] < 1):
        raise SystemExit(f"stop_if_length_share {rule!r} must be {{'after': an int >= 1, 'share': between 0 and 1}}")
    for label, command in load_plan(plan_path)[1]:
        if "eval/sample_completions.py" in command and not (flag(command, "--stop-file") and flag(command, "--out")):
            raise SystemExit(f"stop_if_length_share needs step {label} to give --stop-file and --out")
    return rule


def complete_arrivals(path: Path) -> list[dict]:
    """The arrival log's complete lines in order: each ends in a newline and parses; a line still being written, or
    one that does not parse, is not counted."""
    if not path.exists():
        return []
    lines = []
    for line in path.read_text(errors="replace").splitlines(keepends=True):
        if not line.endswith("\n"):
            break
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            lines.append(record)
    return lines


def counts(arrivals: list[dict], completed: int, rule: dict) -> dict:
    length = sum(r.get("finish_reason") == "length" for r in arrivals[:completed])
    return {"completed": completed, "length": length, "share": round(length / completed, 3), "limit": rule["share"]}


def judge(arrivals: list[dict], rule: dict) -> dict | None:
    """The rule applied after every handled answer, in the order the sampler's one writer handled them (the log's
    order): the counts at the first answer, from the rule["after"]th on, after which more than rule["share"] of all
    completed answers ended at finish_reason length; None if there is none yet."""
    length = 0
    for completed, record in enumerate(arrivals, 1):
        length += record.get("finish_reason") == "length"
        if completed >= rule["after"] and length > rule["share"] * completed:
            return counts(arrivals, completed, rule)
    return None


def run_step(command: list[str], rule: dict | None, env: dict, poll: float = 2.0) -> tuple[int, str, dict | None]:
    """Run one step; (exit code, output, the early stop or None). With ``rule``, the sampler's arrival log
    (<out>.arrivals.jsonl) is judged after every handled answer (see judge); the counts are logged every 10 answers
    from rule["after"] on and at a stop, and on a stop the step's --stop-file is written: the sampler sends nothing new, writes the answers in flight, and exits
    SAMPLER_STOPPED_EXIT. Only that exit after this job's own stop file is an early stop."""
    stop_file = Path(flag(command, "--stop-file")) if rule and flag(command, "--stop-file") else None
    arrivals = Path(f"{flag(command, '--out')}.arrivals.jsonl") if stop_file else None
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    output = []
    reader = threading.Thread(target=lambda: output.append(proc.stdout.read()), daemon=True)
    reader.start()
    verdict, wrote_stop, logged = None, False, 0
    while True:
        running = proc.poll() is None
        if arrivals is not None and verdict is None:
            seen = complete_arrivals(arrivals)
            verdict = judge(seen, rule)
            last = verdict["completed"] if verdict else len(seen)
            for completed in range(max(rule["after"], logged + 10) // 10 * 10, last + 1, 10):
                if completed >= rule["after"] and completed > logged:
                    print("EARLY_STOP_CHECK", json.dumps(counts(seen, completed, rule)), flush=True)
                    logged = completed
            if verdict is not None:
                print("EARLY_STOP", json.dumps(verdict), flush=True)
                if running:
                    stop_file.write_text(json.dumps(verdict) + "\n")
                    wrote_stop = True
        if not running:
            break
        time.sleep(poll)
    reader.join()
    early = verdict if wrote_stop and proc.returncode == SAMPLER_STOPPED_EXIT else None
    return proc.returncode, "".join(output), early


TEMPLATE_CHECK = r"""
import json, sys, urllib.request
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(sys.argv[1], revision=sys.argv[2], trust_remote_code=True)
served = sys.argv[4]
msgs = [{"role": "user", "content": "Say hello in one word."}]
off = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
on = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
body = json.dumps({"model": served, "messages": msgs, "max_tokens": 64, "temperature": 0,
                   "chat_template_kwargs": {"enable_thinking": False}}).encode()
req = urllib.request.Request(sys.argv[3] + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
msg = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]
content = msg.get("content") or ""
ok = off.endswith("<think></think>") and on.endswith("<think>\n") and content.strip() and "<think>" not in content \
    and not msg.get("reasoning_content")
print(json.dumps({"ok": bool(ok), "prompt_off_tail": off[-40:], "prompt_on_tail": on[-40:], "content": content[:200],
                  "reasoning_content": (msg.get("reasoning_content") or "")[:200]}))
sys.exit(0 if ok else 1)
"""


def verify_plan(serve: Serve, steps: list[tuple[str, list[str]]]) -> None:
    """SystemExit unless the plan has a step and every step records the revision this job serves."""
    if not steps:
        raise SystemExit("the plan has no step; nothing is served")
    for label, command in steps:
        revision = command[command.index("--model-revision") + 1] if "--model-revision" in command else None
        if revision != serve.revision:
            raise SystemExit(f"step {label} records --model-revision {revision!r}, but this job serves "
                             f"{serve.revision}")


def run_job(out: Path, serve: Serve, steps: list[tuple[str, list[str]]], deadline: float, max_model_len: int,
            early_stop: dict | None = None) -> int:
    """Check, serve, probe and run ``steps`` before ``deadline`` (epoch seconds); 0 only if every step succeeded."""
    try:
        out.mkdir(parents=True)
    except FileExistsError:
        print(f"REPORT {json.dumps({'stopped': f'{out} exists: a run directory is never reused'})}", flush=True)
        return 1
    report = {"model": serve.model, "revision": serve.revision, "served_name": serve.served_name, "steps": []}
    began = time.time()
    server = []  # the vLLM process, once started

    def save(**extra):
        report.update(extra, minutes=round((time.time() - began) / 60, 1))
        (out / "report.json").write_text(json.dumps(report, indent=2))
        print("REPORT", json.dumps({k: v for k, v in report.items() if k not in ("vllm_log", "steps")}), flush=True)

    if began >= deadline:
        save(stopped="the budget ran out before the job started")
        return 1

    def out_of_budget() -> None:
        for proc in server:
            proc.kill()
        save(stopped="budget reached inside the job")
        os._exit(1)  # the sandbox ends with this process

    watchdog = threading.Timer(deadline - began, out_of_budget)
    watchdog.daemon = True
    watchdog.start()

    try:
        verify_plan(serve, steps)
        verify_isolation(Path.cwd())
        verify_steps(Path.cwd(), steps)
        verify_context(Path.cwd(), steps, max_model_len)
    except SystemExit as refusal:
        watchdog.cancel()
        save(stopped=f"refused before vLLM started: {refusal}")
        return 1

    env = dict(os.environ, HF_HOME="/tmp/hf", HALO_ICARUS="path")
    server.append(subprocess.Popen(
        ["vllm", "serve", *serve.vllm_args(), "--host", "127.0.0.1",
         "--port", "8000", "--tensor-parallel-size", os.environ.get("TP", "2"), "--mamba-ssm-cache-dtype", "float32",
         "--reasoning-parser", "nemotron_v3", "--tool-call-parser", "qwen3_coder", "--trust-remote-code",
         "--max-model-len", str(max_model_len)],
        stdout=open("/tmp/vllm.log", "w"), stderr=subprocess.STDOUT, env=env,
    ))
    vllm = server[0]

    def tail() -> str:
        return Path("/tmp/vllm.log").read_text(errors="replace")[-6000:]

    deadline = time.time() + 30 * 60
    while True:
        if vllm.poll() is not None:
            save(stopped="vLLM exited during startup", vllm_log=tail())
            print(tail(), flush=True)
            return 1
        try:
            with urllib.request.urlopen(URL + "/v1/models", timeout=5) as r:
                if serve.served_name in r.read().decode():
                    break
        except OSError:
            pass
        if time.time() > deadline:
            vllm.kill()
            save(stopped="vLLM did not serve within 30 minutes", vllm_log=tail())
            return 1
        time.sleep(5)
    report["serve_minutes"] = round((time.time() - began) / 60, 1)
    save()

    check = subprocess.run([sys.executable, "-c", TEMPLATE_CHECK, MODEL, REVISION, URL, serve.served_name],
                           capture_output=True, text=True, env=env)
    report["template_check"] = (check.stdout + check.stderr)[-3000:]
    if check.returncode != 0:
        vllm.kill()
        save(stopped="reasoning-off template check failed", vllm_log=tail())
        return 1
    save(template_ok=True)

    for label, command in steps:
        t0 = time.time()
        code, output, early = run_step([part.format(out=out) for part in command], early_stop, env)
        report["steps"].append({"step": label, "exit": code, "minutes": round((time.time() - t0) / 60, 1),
                                "tail": output[-1500:], **({"early_stop": early} if early else {})})
        if early and code != 0:  # the plan's rule stopped it: incomplete, reported as a stop, not a failure
            watchdog.cancel()
            vllm.terminate()
            save(stopped_early=f"step {label}: {early['length']} of the first {early['completed']} answers ended at "
                               f"max_tokens (more than {early['limit']:.0%}); nothing new was sent, answers in flight "
                               "were kept", last_step=label, vllm_log=tail()[-2000:])
            return EARLY_STOP_EXIT
        if code != 0:
            vllm.terminate()
            save(stopped=f"step {label} exited {code}", last_step=label, vllm_log=tail()[-2000:])
            return 1
        save(last_step=label)
    watchdog.cancel()
    vllm.terminate()
    save(finished=True, vllm_log=tail()[-2000:])
    return 0


def main() -> int:
    serve, steps = load_plan(sys.argv[2])
    return run_job(Path(sys.argv[1]), serve, steps, float(sys.argv[3]), plan_max_model_len(sys.argv[2], steps),
                   plan_early_stop(sys.argv[2]))


if __name__ == "__main__":
    sys.exit(main())
