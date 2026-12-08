#!/usr/bin/env python3
"""Score one candidate answer for one task with Icarus Verilog and return a JSON verdict.

Verdicts and rewards
--------------------
  status          reward              meaning
  no_module       0.0                 no `module <name>` could be extracted from the answer
  admission_fail  0.0                 the extracted code uses a construct the bench forbids (see ADMISSION)
  compile_fail    0.0                 iverilog rejected the design together with the bench (syntax, elaboration,
                                      wrong port name, missing port ...)
  ran             compiled and simulated; k of n checks passed, accuracy a = k/n, and c = the task's
                  constant_ceiling_checks / n (the best accuracy ANY constant-output design reaches on its vectors):
                  0.05                      if a <= c   (compiles, no functional credit beyond a constant)
                  0.1 + 0.6*(a-c)/(1-c)     if c < a < 1  (partial credit, strictly inside (0.1, 0.7))
                  1.0                       if a == 1
  sim_fail        0.0                 compiled, but the simulator hung (timed out twice), crashed or printed no
                                      well-formed summary, AND the reference passes every check on the same bench
                                      in a fresh run, so the design caused it (for example a zero-delay loop)
  unscored        null                infrastructure problem: tool missing, compile timeout (after one retry), bench
                                      tampered, a compiler or simulator failure that the reference reproduces, or a
                                      candidate that fails two different ways on two runs.
                                      Never a number, so the builder drops it instead of training on it.

A compile or simulation failure (other than a hang) while the reference passes is checked by running the candidate
once more: a failure that does not recur was the tools', and the second run's verdict stands (`retried` records the
first). The compiled sim.vvp may not exceed MAX_COMPILED_BYTES; it is read as a stream.

Besides status and reward a verdict records `compiled` (iverilog accepted the design with the bench) and
`interface_ok` (the compiled ports equal the spec's); a design that compiles with the wrong ports is compile_fail
with compiled true and interface_ok false. Compiler and simulator run in their own process group with a minimal
environment (no credentials), a wall-clock limit and at most MAX_OUTPUT_BYTES of captured output; the bench must
report every check index 0..n-1 exactly once.

Why this mapping: Halo's default advantage (quantile_norm, inverse normal CDF of ranks) depends only on the ORDER of
rewards inside a group, so the mapping's job is the ordering compile-fail < compiles-but-wrong < partly right < fully
right, with more checks passed ranking higher. Each check is one vector (one input or one clock cycle), so a
realistic bug that is wrong on some vectors earns partial credit. The chance correction against c stops a constant
output from collecting credit on tasks where one output word is common (a parity bit is 0 half the time). Under value-based advantages (z_norm, minmax) magnitudes matter too: the
0.3 gap between the best partial (< 0.7) and a full pass keeps "all checks pass" dominant, and the 0.05 step for a
design that compiles but passes nothing is small next to any functional credit, so a stub cannot outrank a partly
right design.

Extraction (deterministic, documented in README.md)
---------------------------------------------------
  1. Drop every <think>...</think> block; if a lone </think> remains, drop everything before it.
  2. Collect Markdown code fences (```lang ... ```). Keep the fences that contain `module <name>` as a whole word.
     If any, the LAST such fence is the design. `module automatic <name>` and `module static <name>` count.
  3. Otherwise, if the plain text contains `module <name>`, the design runs from the start of the first line that
     begins with `module` (or a backtick directive such as `timescale, never a ``` fence line) to the end of the
     last `endmodule`. This also recovers a fence that was opened and never closed.
  4. Otherwise: no_module.
"""

import argparse
import collections
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = ROOT / "tasks"
TB_PLACEHOLDER = "__HALO_TB__"
COMPILE_TIMEOUT_S = 30
SIM_TIMEOUT_S = 30
MAX_OUTPUT_BYTES = 1 << 20  # the largest bench prints about 70 KB
MAX_COMPILED_BYTES = 4 << 20  # the largest reference compiles to about 15 KB; iverilog may not write more
PREFLIGHT_TASK = "abs_diff8"  # a hand-written task whose reference must pass on its bench before anything is scored


def sim_timeout() -> float:
    """Seconds per vvp attempt; HALO_SIM_TIMEOUT overrides it (the tests use a short one)."""
    return float(os.environ.get("HALO_SIM_TIMEOUT", SIM_TIMEOUT_S))
# Side-effect-free functions a synthesizable design may use; anything else that starts with $ is refused.
ALLOWED_SYSTEM_FUNCS = {"$signed", "$unsigned", "$clog2", "$bits", "$countones", "$onehot", "$onehot0", "$size",
                        "$high", "$low", "$left", "$right", "$increment", "$dimensions"}
# ADMISSION: a candidate may not call system tasks (it could print a fake summary or read the vectors), use force or
# release on other signals, or pull in files. Comments and string literals are removed before the scan, so text in a
# comment never zeroes a correct design. The scan reads Verilog tokens, so `$` inside an identifier (data$reg) or an
# escaped identifier (\\force ) is a name, not a system task or keyword.
FORBIDDEN_KEYWORDS = ("force", "release", "deassign")
FORBIDDEN_DIRECTIVES = ("`include",)


def reward_for(status: str, passed: int | None = None, total: int | None = None,
               ceiling_checks: int = 0) -> float | None:
    """See the module docstring. ``ceiling_checks`` is meta.json's constant_ceiling_checks (c = ceiling_checks/n)."""
    if status in ("no_module", "admission_fail", "compile_fail", "sim_fail"):
        return 0.0
    if status == "ran":
        if passed == total:
            return 1.0
        if passed <= ceiling_checks:
            return 0.05
        return round(0.1 + 0.6 * (passed - ceiling_checks) / (total - ceiling_checks), 6)
    return None


# ---------------------------------------------------------------- extraction
FENCE_RE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[ \t]*\r?\n(.*?)```", re.S)


def module_re(module: str) -> re.Pattern:
    return re.compile(r"\bmodule\s+(?:(?:automatic|static)\s+)?" + re.escape(module) + r"(?![A-Za-z0-9_$])")


def extract_design(answer: str, module: str) -> tuple[str | None, str]:
    text = re.sub(r"<think>.*?</think>", "", answer, flags=re.S)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    mod_re = module_re(module)
    fences = [body for _, body in FENCE_RE.findall(text) if mod_re.search(body)]
    if fences:
        return fences[-1].strip() + "\n", "fence"
    if mod_re.search(text):
        lines = text.splitlines(keepends=True)
        start = next((i for i, ln in enumerate(lines) if re.match(r"\s*(module\b|`[A-Za-z])", ln)), None)
        end = text.rfind("endmodule")
        if start is not None and end != -1:
            offset = sum(len(ln) for ln in lines[:start])
            if offset < end:
                return text[offset:end + len("endmodule")].strip() + "\n", "plain"
    return None, "none"


def strip_comments_and_strings(code: str) -> str:
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.S)
    code = re.sub(r"//[^\n]*", " ", code)
    return re.sub(r'"(?:\\.|[^"\\])*"', '""', code)


# Verilog tokens, longest first: escaped identifier, sized number, identifier ($ allowed after the first character),
# system name, compiler directive, any other character.
TOKEN_RE = re.compile(
    r"\\\S+|\d*'[sS]?[bBoOdDhH]\s*[0-9a-fA-FxXzZ?_]+|[A-Za-z_][A-Za-z0-9_$]*|\$[A-Za-z0-9_$]+"
    r"|`[A-Za-z_][A-Za-z0-9_$]*|\S"
)


def admission_problems(code: str) -> list[str]:
    tokens = set(TOKEN_RE.findall(strip_comments_and_strings(code)))
    problems = [f"system task {t}" for t in sorted(tokens) if t.startswith("$") and t not in ALLOWED_SYSTEM_FUNCS]
    problems += [f"keyword {kw}" for kw in FORBIDDEN_KEYWORDS if kw in tokens]
    problems += [f"directive {d}" for d in FORBIDDEN_DIRECTIVES if d in tokens]
    return problems


# ---------------------------------------------------------------- tools
BUNDLED_ICARUS = ROOT / "third_party" / "icarus"  # Icarus Verilog 13.0 built in halo:hopper-1.3.0 (Linux x86-64)


def _bundle_applies() -> bool:
    """The bundled build runs on Linux x86-64 unless HALO_ICARUS=path asks for the tools on PATH."""
    if os.environ.get("HALO_ICARUS", "bundled") == "path":
        return False
    return sys.platform == "linux" and platform.machine() == "x86_64" and BUNDLED_ICARUS.is_dir()


def _tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(str(f.relative_to(root)).encode() + hashlib.sha256(f.read_bytes()).digest())
    return digest.hexdigest()


def _stage_bundle(bundle: Path = BUNDLED_ICARUS) -> Path:
    """A copy of the bundled build with its executable bits set: a checkout may drop them. Staged once per content;
    an existing staged copy is used only if this user owns it, nobody else can write it, and its files hash to the
    bundle's, else a fresh private copy is staged."""
    want = _tree_digest(bundle)
    target = Path(tempfile.gettempdir()) / f"halo-icarus-{os.getuid()}-{want[:16]}"
    if target.is_dir():
        st = target.stat()
        if st.st_uid == os.getuid() and not st.st_mode & 0o022 and _tree_digest(target) == want:
            return target
        target = Path(tempfile.mkdtemp(prefix="halo-icarus-private-")) / "icarus"
    staging = Path(tempfile.mkdtemp(prefix="halo-icarus-staging-"))
    shutil.copytree(bundle, staging / "icarus")
    for f in (staging / "icarus").rglob("*"):
        if f.is_file() and f.read_bytes()[:4] == b"\x7fELF":
            f.chmod(0o755)
    try:
        os.rename(staging / "icarus", target)  # atomic: a concurrent stager's copy is identical
    except OSError:
        if not target.is_dir():
            raise
    shutil.rmtree(staging, ignore_errors=True)
    return target


_simulator: dict[str, list[str]] = {}
tool_group = {"own": True}  # False after share_process_group()


def simulator() -> dict[str, list[str]]:
    """The command prefix for iverilog and vvp: the bundled build on Linux x86-64, else the tools on PATH."""
    if not _simulator:
        if _bundle_applies():
            base = _stage_bundle()
            ivl = str(base / "lib" / "ivl")
            _simulator.update(iverilog=[str(base / "bin" / "iverilog"), "-B", ivl],
                              vvp=[str(base / "bin" / "vvp"), "-M", ivl])
        else:
            _simulator.update({tool: [shutil.which(tool)] for tool in ("iverilog", "vvp") if shutil.which(tool)})
    return _simulator


def require_simulator():
    tools = simulator()
    missing = [tool for tool in ("iverilog", "vvp") if tool not in tools]
    if missing:
        raise SystemExit(f"Icarus Verilog preflight failed: {', '.join(missing)} missing from PATH "
                         "(no bundled build for this platform; tested with Icarus Verilog 13.0)")
    for tool, cmd in tools.items():
        r = _version(cmd)
        if r is None or r.returncode != 0 or "Icarus Verilog" not in r.stdout:
            raise SystemExit(f"Icarus Verilog preflight failed: {cmd[0]} -V "
                             f"{'timed out' if r is None else f'exited {r.returncode} and printed {r.stdout[:300]!r}'}")
    d, meta = load_task(PREFLIGHT_TASK)
    result = _compile_and_run(d, meta, (d / "ref.v").read_text())
    if result["kind"] != "ok" or result["passed"] != meta["checks"]:
        raise SystemExit(f"Icarus Verilog preflight failed: the reference of {PREFLIGHT_TASK} did not pass its bench "
                         f"({result['kind']}: {result.get('reason', '')[:300]})")


def tool_versions() -> dict:
    out = {"icarus_source": "bundled" if _bundle_applies() else "PATH"}
    for tool in ("iverilog", "vvp"):
        cmd = simulator().get(tool)
        if cmd is None:
            out[tool] = None
            continue
        r = _version(cmd)
        first = r.stdout.splitlines() if r is not None else []
        out[tool] = first[0] if first else "unknown"
    return out


def _version(cmd: list[str]) -> subprocess.CompletedProcess | None:
    """``<tool> -V`` through the capped runner, in a scratch directory; None on timeout."""
    with tempfile.TemporaryDirectory(prefix="halo-score-") as tmp:
        return _run_once([*cmd, "-V"], Path(tmp), 30)


def _tool_env(cmd: list[str], cwd: Path | None = None) -> dict[str, str]:
    """The whole environment a tool sees: no inherited variables, so no credentials reach model-written code."""
    env = {"PATH": f"{Path(cmd[0]).parent}:/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}
    if cwd is not None:
        env.update(HOME=str(cwd), TMPDIR=str(cwd))
    return env


def share_process_group() -> None:
    """Start this process's tools in its own process group from now on, instead of a new session each, so a watchdog
    that measures and kills the group sees them; a tool past its limit is then stopped with kill_tree."""
    tool_group["own"] = False


def _wait_stopped(pid: int) -> None:
    """Until ``pid`` is stopped, a zombie or gone (at most about 2 s)."""
    for _ in range(100):
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if state[:1] in ("", "T", "Z"):
            return
        time.sleep(0.02)


def kill_tree(pid: int) -> None:
    """SIGKILL ``pid`` and every process below it. Each process is stopped before its children are listed, top down,
    so none can start another unseen; then all are killed."""
    frozen, todo = [], [pid]
    while todo:
        p = todo.pop()
        try:
            os.kill(p, signal.SIGSTOP)
        except ProcessLookupError:
            continue
        _wait_stopped(p)
        frozen.append(p)
        found = subprocess.run(["pgrep", "-P", str(p)], capture_output=True, text=True).stdout.split()
        todo += [int(c) for c in found]
    for p in frozen:
        try:
            os.kill(p, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _run_once(cmd, cwd, timeout, file_limit: int | None = None) -> subprocess.CompletedProcess | None:
    """Run with stderr merged into stdout, in a new session unless share_process_group() was called. None on timeout
    (the tool and anything it started are killed). Output past MAX_OUTPUT_BYTES kills it too, while it runs: at most
    that many bytes are ever read. The result then has returncode -9 and `overflow` set. ``file_limit`` bounds the
    files the tool writes (see below)."""
    own = tool_group["own"]
    env = _tool_env(cmd, cwd)
    if file_limit is not None:
        # The shell's file-size limit holds for the tool and anything it starts: a write past it fails, so no file it
        # writes can fill the disk. Its unit is 512 or 1024 bytes depending on the shell, so the limit is 1 to 2 times
        # file_limit.
        cmd = ["/bin/sh", "-c", 'ulimit -f "$0" && exec "$@"', str(-(-file_limit // 512)), *cmd]
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            env=env, start_new_session=own)
    timed_out = threading.Event()

    def stop():
        if own:
            _kill_group(proc)
        else:
            kill_tree(proc.pid)

    def kill():
        timed_out.set()
        stop()

    timer = threading.Timer(timeout, kill)
    timer.start()
    try:
        data = proc.stdout.read(MAX_OUTPUT_BYTES + 1)
        overflow = len(data) > MAX_OUTPUT_BYTES
        if overflow:
            stop()
        proc.stdout.close()
        proc.wait()
    finally:
        timer.cancel()
    if timed_out.is_set():
        return None
    result = subprocess.CompletedProcess(cmd, proc.returncode, data[:MAX_OUTPUT_BYTES].decode(errors="replace"), "")
    result.overflow = overflow
    return result


def _kill_group(proc):
    try:
        os.killpg(proc.pid, 9)
    except (ProcessLookupError, PermissionError):
        pass


def _run(cmd, cwd, timeout, file_limit: int | None = None):
    """(completed process or None on timeout, attempts); retried once on timeout, since a loaded host can stall a
    tool."""
    for attempt in (1, 2):
        result = _run_once(cmd, cwd, timeout, file_limit)
        if result is not None:
            return result, attempt
    return None, 2


def task_dir(task: str | Path) -> Path:
    """An existing directory as given (absolute or relative to the working directory), else tasks/<id>."""
    p = Path(task)
    return p if p.is_dir() else TASKS / str(task)


def load_task(task: str | Path) -> tuple[Path, dict]:
    d = task_dir(task)
    meta = json.loads((d / "meta.json").read_text())
    return d, meta


def verify_bench(d: Path, meta: dict) -> str | None:
    """The prompt and the bench must be the files meta.json was generated from: an edited spec.md would be sampled
    against the old expectations. None, or what is wrong."""
    for name in ("spec.md", "tb.v", "vectors.hex"):
        want = meta["sha256"].get(name)
        if want is None or hashlib.sha256((d / name).read_bytes()).hexdigest() != want:
            return f"{name} does not match meta.json sha256 (task tampered or stale; run gen_bench.py --check)"
    # The check count and the constant ceiling the reward uses must be the ones the hashed vectors give: one vector
    # per check, the ceiling the count of the most common expected output word.
    out_mask = (1 << sum(p["width"] for p in meta["outputs"])) - 1
    words = collections.Counter(int(w, 16) & out_mask for w in (d / "vectors.hex").read_text().split())
    if sum(words.values()) != meta["checks"] or max(words.values()) != meta["constant_ceiling_checks"]:
        return ("meta.json checks or constant_ceiling_checks disagree with vectors.hex (task tampered or stale; run "
                "gen_bench.py --check)")
    return None


def score(task_id: str | Path, answer: str, full_log: bool = False) -> dict:
    """The verdict on ``answer`` (see the module docstring). With ``full_log`` a compiler failure also carries
    "compile_log", the compiler's whole output (its "reason" is cut to 2,000 characters for display), and only when
    that output is complete (not cut at MAX_OUTPUT_BYTES); nothing else changes."""
    d, meta = load_task(task_id)
    module = meta["module"]
    verdict = {"task": str(task_id), "module": module, "status": None, "reward": None, "passed": None,
               "total": meta["checks"], "reason": "", "extraction": None, "design_sha256": None,
               "compiled": None, "interface_ok": None}

    def done(status, reason="", passed=None):
        verdict.update(status=status, reason=reason, passed=passed,
                       reward=reward_for(status, passed, meta["checks"], meta["constant_ceiling_checks"]))
        return verdict

    design, how = extract_design(answer, module)
    verdict["extraction"] = how
    if design is None:
        return done("no_module", f"no `module {module}` found in the answer")
    verdict["design_sha256"] = hashlib.sha256(design.encode()).hexdigest()
    problems = admission_problems(design)
    if problems:
        return done("admission_fail", "; ".join(problems))

    if set(simulator()) != {"iverilog", "vvp"}:
        return done("unscored", "iverilog/vvp not found (no bundled build for this platform, none on PATH)")
    tamper = verify_bench(d, meta)
    if tamper:
        return done("unscored", tamper)

    result = _compile_and_run(d, meta, design)
    if result["kind"] in RETRIED_KINDS and _reference_passes(d, meta):
        # The reference passes, so the tools work: run the candidate again. A failure it does not repeat was the
        # tools' (a transient fault), never the design's.
        again = _compile_and_run(d, meta, design)
        if again["kind"] != result["kind"]:
            if again["kind"] in RETRIED_KINDS or again["kind"] in ("compile_timeout", "sim_timeout"):
                return done("unscored", f"the candidate failed two ways on two runs ({result['reason'][:200]}; then "
                                        f"{again['reason'][:200]}): a tool fault, not a verdict")
            verdict["retried"] = f"{result['kind']} on the first run: {result['reason'][:200]}"
            result = again
    verdict["seconds"] = result.get("seconds")
    kind = result["kind"]
    verdict["compiled"] = kind not in ("compile_timeout", "compile_fail")
    verdict["interface_ok"] = None if not verdict["compiled"] else kind != "interface_mismatch"
    if kind == "compile_timeout":
        return done("unscored", f"iverilog timed out twice ({COMPILE_TIMEOUT_S}s)")
    if kind == "compile_fail":
        # A compiler that cannot build the reference either is broken: that is not the candidate's fault.
        control = _reference_compiles(d, meta)
        if control is not None:
            verdict["compiled"] = None
            return done("unscored", f"{result['reason'][:300]}; the reference does not compile either: {control}")
        if full_log and "log" in result:
            verdict["compile_log"] = result["log"]
        return done("compile_fail", result["reason"])
    if kind == "interface_mismatch":
        return done("compile_fail", result["reason"])
    if kind == "ok":
        verdict["checks"] = result["checks"]
        return done("ran", "", result["passed"])
    # The simulator hung, crashed or printed no well-formed summary. Decide who caused it by running the reference on
    # the same bench in a fresh directory: if the reference passes every check, the bench and the tools are fine and
    # the candidate caused the failure (sim_fail, 0.0). Otherwise it is an infrastructure problem (unscored).
    control = _compile_and_run(d, meta, (d / "ref.v").read_text())
    if control["kind"] == "ok" and control["passed"] == meta["checks"]:
        return done("sim_fail", f"{result['reason']} (reference passes on this bench, so the design caused it)")
    return done("unscored", f"{result['reason']}; reference control: {control['kind']}")


_reference_ok: dict[str, None] = {}
# Candidate failures run a second time before they count against the design (a hang is not: each simulator attempt
# was already retried once on a timeout).
RETRIED_KINDS = ("compile_fail", "sim_crash", "bad_summary", "bench_error", "sim_overflow")


def _reference_passes(d: Path, meta: dict) -> bool:
    return _reference_compiles(d, meta) is None


def _reference_compiles(d: Path, meta: dict) -> str | None:
    """None if the task's reference compiles and passes its bench (remembered per task); else what went wrong."""
    key = str(d.resolve())
    if key in _reference_ok:
        return None
    control = _compile_and_run(d, meta, (d / "ref.v").read_text())
    if control["kind"] == "ok" and control["passed"] == meta["checks"]:
        _reference_ok[key] = None
        return None
    return f"{control['kind']}: {control.get('reason', '')[:300]}"


def interface_mismatch(vvp, meta: dict) -> str | None:
    """How the compiled design's ports differ from the spec's, read from the bench's `dut` scope in the compiled file
    (an iterable of its lines, read as a stream): Icarus pads or prunes a port of another width and leaves an extra
    port unconnected, so the bench alone misses both."""
    want = {(p["name"], "OUTPUT" if p in meta["outputs"] else "INPUT", p["width"]) for p in meta["inputs"] + meta["outputs"]}
    if meta["kind"] == "seq":
        want.add(("clk", "INPUT", 1))
    lines = iter(vvp.splitlines() if isinstance(vvp, str) else vvp)
    if next((ln for ln in lines if re.search(r'\.scope module, "dut" ', ln)), None) is None:
        return "no dut instance in the compiled design"
    got = set()
    for ln in lines:
        m = re.match(r'\s*\.port_info \d+ /(\w+) (\d+) "([^"]+)";', ln)
        if not m:
            if got:
                break
            continue
        got.add((m.group(3), m.group(1), int(m.group(2))))
    if got == want:
        return None
    extra = sorted(f"{n} {d.lower()} [{w}]" for n, d, w in got - want)
    missing = sorted(f"{n} {d.lower()} [{w}]" for n, d, w in want - got)
    return "; ".join(part for part in (f"unexpected {extra}" if extra else "", f"expected {missing}" if missing else "")
                     if part)


def _compile_and_run(d: Path, meta: dict, design: str) -> dict:
    """Compile ``design`` with the task's bench and simulate it once (each tool retried once on a timeout)."""
    tb_name = "tb_" + secrets.token_hex(8)
    nonce = secrets.token_hex(16)
    with tempfile.TemporaryDirectory(prefix="halo-score-") as tmp:
        tmpd = Path(tmp)
        (tmpd / "dut.v").write_text(design)
        (tmpd / "tb.v").write_text((d / "tb.v").read_text().replace(TB_PLACEHOLDER, tb_name))
        shutil.copy(d / "vectors.hex", tmpd / "vectors.hex")
        t0 = time.monotonic()
        comp, _ = _run([*simulator()["iverilog"], "-g2012", "-s", tb_name, "-o", "sim.vvp", "tb.v", "dut.v"], tmpd,
                       COMPILE_TIMEOUT_S, file_limit=MAX_COMPILED_BYTES + (1 << 20))
        if comp is None:
            return {"kind": "compile_timeout", "reason": "iverilog timed out"}
        compiled = tmpd / "sim.vvp"
        # The file limit leaves a margin, so a design past the cap is still seen past it here, whatever the tool did.
        if compiled.exists() and compiled.stat().st_size > MAX_COMPILED_BYTES:
            return {"kind": "compile_fail",
                    "reason": f"the compiled design is larger than the {MAX_COMPILED_BYTES} bytes cap"}
        if comp.returncode != 0:
            msg = (comp.stderr or comp.stdout).strip().replace(str(tmpd) + "/", "")
            # The log is whole only when the reader did not stop at MAX_OUTPUT_BYTES.
            return {"kind": "compile_fail", "reason": msg[:2000], **({} if comp.overflow else {"log": msg})}
        with compiled.open(errors="replace") as vvp:
            mismatch = interface_mismatch(vvp, meta)
        if mismatch:
            return {"kind": "interface_mismatch", "reason": f"interface does not match the spec: {mismatch}"}
        sim, _ = _run([*simulator()["vvp"], "-n", "sim.vvp", f"+nonce={nonce}"], tmpd, sim_timeout())
        seconds = round(time.monotonic() - t0, 3)
        if sim is None:
            return {"kind": "sim_timeout", "reason": f"vvp timed out twice ({sim_timeout()}s)", "seconds": seconds}
        out = sim.stdout
        if sim.overflow:
            return {"kind": "sim_overflow", "reason": f"vvp printed more than {MAX_OUTPUT_BYTES} bytes",
                    "seconds": seconds}
        if sim.returncode != 0:
            return {"kind": "sim_crash", "reason": f"vvp exited {sim.returncode}", "seconds": seconds}
        if "HALOERR" in out:
            return {"kind": "bench_error", "reason": "bench reported " + ",".join(re.findall(r"HALOERR (\S+)", out)),
                    "seconds": seconds}
        checks = re.findall(rf"^HALOCHK {nonce} (\d+) (PASS|FAIL)$", out, re.M)
        summary = re.findall(rf"^HALOSUM {nonce} (\d+) (\d+)$", out, re.M)
        if len(summary) != 1 or len(checks) != meta["checks"]:
            return {"kind": "bad_summary", "reason": f"expected {meta['checks']} checks and 1 summary, got "
                                                     f"{len(checks)} and {len(summary)}", "seconds": seconds}
        if sorted(int(i) for i, _ in checks) != list(range(meta["checks"])):
            return {"kind": "bad_summary", "reason": f"check indices are not 0..{meta['checks'] - 1} once each",
                    "seconds": seconds}
        k, n = int(summary[0][0]), int(summary[0][1])
        if n != meta["checks"] or k != sum(1 for _, st in checks if st == "PASS"):
            return {"kind": "bad_summary", "reason": "summary disagrees with the per-check lines", "seconds": seconds}
        checks.sort(key=lambda c: int(c[0]))
        return {"kind": "ok", "passed": k, "checks": "".join("1" if st == "PASS" else "0" for _, st in checks),
                "seconds": seconds}


def provenance() -> dict:
    """What a verdict depends on besides the answer: this repo's commit and the simulator version."""
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True)
    return {"repo_commit": commit.stdout.strip() or None, "repo_dirty": bool(dirty.stdout.strip()),
            **tool_versions(), "iverilog_flags": "-g2012"}


def main():
    ap = argparse.ArgumentParser(description="Score a candidate Verilog answer against one task's bench.")
    ap.add_argument("task", help="an item directory (absolute, or relative to the working directory) or a task id "
                                 "under tasks/")
    ap.add_argument("answer", help="file with the model answer (raw text, fences allowed); '-' reads stdin")
    a = ap.parse_args()
    text = sys.stdin.read() if a.answer == "-" else Path(a.answer).read_text()
    print(json.dumps(score(a.task, text), indent=2))


if __name__ == "__main__":
    main()
