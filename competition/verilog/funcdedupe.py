#!/usr/bin/env python3
"""Functional overlap: find evaluation items whose reference computes what a training reference computes, under a
renaming and reordering of ports, by simulating both on shared inputs. Text checks (overlap.py) cannot see a renamed
circuit; this can.

    python3 funcdedupe.py --train /path/to/train-seed1 --train hand-train --eval items/eval-seed5 \\
        --eval items/dev-seed3 --eval items/val-seed4 --report items/funcdedupe-report.json [--drop]

Candidates: a training reference is compared with an eval reference when both are combinational or both sequential
and their inputs (the clock aside) have the same widths up to order. For every bijection of equal-width inputs (at
most 24, drawn lazily; a pair with more is listed under "incomplete_searches"), both designs run in an Icarus bench on
the same stimulus (at most 48 training instances and 4,000 mask registers per bench), and every bit of every eval
output that varies on its own bench is compared with every bit of every training output on every vector (!==, so an
unknown on one side only is a difference). The stimulus is the eval item's own bench inputs (which reach its corner
cases, and for a sequential item its resets and pattern hits), followed for a combinational item by every input word
when the inputs total 16 bits or fewer, else 3,000 random words. Tools run through score.py's simulator (bundled
Icarus where it applies) with time and output limits, and a bench counts only on exit 0 with exactly the expected
records.

A full match: under one input bijection, every varying "main" eval output (the outputs wider than one bit, or all
outputs when every output is one bit) equals a training output of its width (or its complement), bit for bit in
order, on every vector.
A partial match: some eval output equals a training output, or some varying eval bit equals some training output bit
on every vector (a shared less-than flag, or a parity flag that is bit 0 of a count). Equal to the complement counts
the same way, in every layer, and is reported with a "~". Every varying bit is compared unless the wire rule is applied
(--skip-wire-bits; isolation.py applies it from isolation_sets.json): then an eval bit equal to one input bit or its
inverse on every vector is skipped and reported, never one that depends on two or more inputs. Both are findings; with --drop only items with a full
match (or an operation match) are removed from their set folder, its manifest is rewritten without them, and each is
appended to rejected.jsonl with the matching training item.

Four layers, each reported on its own, and a coverage report:

  operation     the eval item's operation (operations.json) is one a training item computes. This is the main
                gate: generate.py never draws a train operation for eval, dev or val, so any hit is an error.
  same_shape    the simulation above, at the widths the items were generated with.
  common_width  for a pair of families that each declare COMMON_WIDTH (the one parameter that sets the port widths,
                with every value the generator builds), both references are rebuilt at shared widths, keeping every
                other parameter, and simulated as above. Two widths are used, the smallest and the largest value
                both families build that is not a power of two (one when only one exists), and a pair is full only
                when it is full at every width. This catches a renamed circuit at another size (an 8-bit msb index
                against a 16-bit priority encoder), which same_shape cannot see. Each variant (family and
                parameters other than the width) is built once per width.
  fsm           for table-driven machines (randfsm and the control families), the minimal reachable Moore machine
                from reset, its states numbered breadth-first, its output bits treated as one packed word whose bit
                order does not matter, minimised over input-bit orders. Equal machines are a full match; one output
                bit's machine in common is a partial match. A machine split over two ports matches one packed into
                a single port.
  coverage      how every (eval, training) pair is decided: compared by a layer above, decided by kind
                (combinational against sequential), decided by operation (no layer compared them, their
                interfaces never becoming candidates, and their operations differ), or undecided.

The exit status is 1 when any layer finds a full or partial match (0 after --drop when only full matches were
found, all of them dropped), when any search was incomplete, or when any pair is undecided.

With --drop (needs --min-kept; an official set also needs --confirm-official, since a finite trace is a candidate
until confirmed), every edited set is checked first, rebuilt as a staged copy and verified; then one transaction
journal naming every set (with a count and checksum) is written atomically, and only then is each set changed in place
(manifest replaced atomically, dropped items removed). The journal is .funcdedupe-drop.json beside this script, wherever
the sets live. After an interruption, --finish-drop completes every set of a complete journal and refuses an incomplete
one; a stage left before the journal was written is removed by the next --drop. A set given on the wrong side (a training set
as --eval, an evaluation set as --train) is refused.

    python3 funcdedupe.py --known-leaks items/retired-0b63d4ba/eval-seed2.manifest.jsonl \\
        --report data/known-leaks-report.json

rebuilds the 17 pinned leaks of the retired 0b63d4ba official set (its zerocount msb_index and lsb_index items) and
checks each against every training-region priority encoder; exit 1 unless same_shape or common_width catches every
one in full.
"""

import argparse
import collections
import dataclasses
import functools
import hashlib
import itertools
import math
import json
import multiprocessing
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from pathlib import Path

from score import kill_tree, require_simulator, share_process_group, simulator, tool_group
from tasksets import EVAL_ROLES, HAND, ROOT, TRAIN_ROLES, TaskSet, load_taskset, read_rows, resolve_dir
from vgen import machines
from vgen.families import FAMILIES, OPERATION, build_item, draw_params
from vgen.items import identity, item_files, item_rng

EXHAUSTIVE_BITS = 16  # every input word up to 65,536: proves wires at widths such as the common width 15
COMB_RANDOM = 3000
MAX_MAPPINGS = 24
MAX_INSTANCES = 48  # training instances (candidate x mapping) per simulated bench
MAX_MASKS = 4000  # mask registers (eval bit x training output x instance) per simulated bench
COMPILE_TIMEOUT_S = 300
RUN_TIMEOUT_S = 1800
MAX_OUTPUT_BYTES = 16 << 20  # per stream; a bench prints one short record per comparison
POOL_WINDOW = 16  # jobs submitted to the pool and not yet read back
POLL_S = 0.01  # how often a running tool's output size and time are checked
DEFAULT_WORKERS = min(max(1, multiprocessing.cpu_count() - 1), 4)
RECORD = re.compile(r"(FD|FW) (\d+|-) (\d+|-) (\w+) (\d+) (\w+|-) ([01]+) ([01]+)")
# The retired 0b63d4ba official set's zerocount msb_index and lsb_index rows: the priority-encoder index renamed.
KNOWN_LEAKS = (
    "3cde9a3f06bd55a9", "3e375b0674f0a1e0", "3fbc36d54e30ba2b", "4ec1a7d44162bb9b", "508275c1e8b0e92f",
    "5743791f7921b951", "57fc411b2931ed75", "60d1f205d3a3d57f", "6a6e060dc367d0e2", "6e7d9cb5751ddf65",
    "8331ca92078a859b", "8d9e4b6d52fd2794", "95ac15b2fec0ca85", "ae7da94bee60f289", "ceeec25a48b96956",
    "d8992ff628633046", "f59fc04a9f3d5fbd",
)
KNOWN_LEAK_DRAWS = 2000  # training-region draws to enumerate every distinct priority encoder (28)
# Control families whose Moore table vgen.ctrl builds.
TABLE_FAMILIES = frozenset({"traffic", "vending", "handshake", "rrarb", "lockarb", "syncfifo", "lifo", "fourphase",
                            "pwm"})
DROPPABLE_ROLES = frozenset({"eval", "dev", "val", "eval-params"})
DROP_JOURNAL = ROOT / ".funcdedupe-drop.json"  # the one --drop transaction journal, wherever the sets live
BEHAVIOURAL = ("same_shape", "common_width", "fsm")
# The indexed training designs forked workers inherit from run_layers, and whether the wire rule applies: an eval
# bit equal to one input bit or its inverse on every vector is skipped (reported, never compared) only when True.
# Scratch: the folder run_layers makes for every bench of its run and removes however the run ends (None: the system
# temporary folder).
worker_state = {"train": [], "skip_wires": False, "scratch": None}


@dataclass(frozen=True)
class Design:
    name: str  # set/item id, for the report
    module: str
    kind: str
    inputs: tuple  # ((port, width), ...) without the clock
    outputs: tuple
    ref: str
    stimulus: tuple = ()  # input words of the design's own bench, in order
    varying: frozenset = frozenset()  # outputs that take more than one value on that bench
    family: str = ""  # the generator family, or the hand task id
    params: str = ""  # canonical JSON of the generator parameters ("" for a hand task)
    operation: str = ""
    table: tuple | None = None  # (input bits, output bits, next-state rows, output word per state) of a Moore table
    vbits: frozenset | None = None  # (output, bit) for every bit that takes both values on the own bench; None: all
    reset: tuple | None = None  # (reset port, active level) of a sequential design, from meta.json


def fsm_table(family: str, params: str, out_bits: int) -> tuple | None:
    """The Moore table of a table-driven family (randfsm, and the control families built on vgen.ctrl), else None."""
    if not params or family not in FAMILIES:
        return None
    p = json.loads(params)
    if family == "randfsm":
        nxt, out, nin = p["next"], p["out"], p["nin"]
    elif family in TABLE_FAMILIES:
        module = FAMILIES[family]
        m = module.machine(p)
        nxt, out, nin = m["next"], m["out"], (len(m["next"][0]) - 1).bit_length()
    else:
        return None
    return nin, out_bits, tuple(tuple(row) for row in nxt), tuple(out)


def design_of(d: Path, label: str, family: str, params: str, operation: str) -> Design:
    """The design in item directory ``d`` (its meta.json ports, vectors.hex stimulus and ref.v)."""
    return design_from_text((d / "meta.json").read_text(), (d / "vectors.hex").read_text(), (d / "ref.v").read_text(),
                            label, family, params, operation)


def design_from_text(meta_text: str, vectors: str, ref: str, label: str, family: str, params: str,
                     operation: str) -> Design:
    meta = json.loads(meta_text)
    ins = tuple((p["name"], p["width"]) for p in meta["inputs"])
    outs = tuple((p["name"], p["width"]) for p in meta["outputs"])
    iw, ow = sum(w for _, w in ins), sum(w for _, w in outs)
    words = [int(x, 16) & ((1 << (iw + ow)) - 1) for x in vectors.split()]
    seen, bits, pos = {}, set(), ow
    for n, w in outs:
        pos -= w
        seen[n] = {word >> pos & ((1 << w) - 1) for word in words}
        bits |= {(n, b) for b in range(w) if len({v >> b & 1 for v in seen[n]}) > 1}
    return Design(
        label, meta["module"], meta["kind"], ins, outs, ref,
        tuple(word >> ow for word in words), frozenset(n for n, vals in seen.items() if len(vals) > 1),
        family, params, operation, fsm_table(family, params, ow), frozenset(bits),
        (meta["reset"]["port"], meta["reset"]["active"]) if meta.get("reset") else None,
    )


def design_from_item(item, label: str) -> Design:
    """A design straight from a built vgen Item, without writing it to disk."""
    files = item_files(item)
    return design_from_text(files["meta.json"], files["vectors.hex"], files["ref.v"], label, item.family,
                            json.dumps(item.params, sort_keys=True), OPERATION[item.family])


def load_dir(d: Path, label: str) -> Design:
    """An item this module (or a test) just built and wrote to ``d``: family and parameters from its item.json."""
    info = json.loads((d / "item.json").read_text())
    return design_of(d, label, info["family"], json.dumps(info["params"], sort_keys=True), OPERATION[info["family"]])


def designs_of(taskset: TaskSet) -> list[Design]:
    """Every design of a set; a sequential hand-train task also carries its machine table (vgen.machines' step model,
    checked against the task's golden), so the fsm layer compares it with generated machines."""
    return [task_design(taskset, t) for t in taskset.tasks]


def task_design(taskset: TaskSet, t) -> Design:
    """The design of one task of ``taskset``, as designs_of builds it."""
    d = design_of(t.dir, f"{taskset.name}/{t.id}", t.family, t.params, t.operation)
    if taskset.name == "hand-train" and t.id in machines.hand_train_seq_tasks():
        nin, nxt, outs = machines.explore(t.id)
        d = dataclasses.replace(d, table=(nin, sum(w for _, w in d.outputs), tuple(map(tuple, nxt)), tuple(outs)))
    return d


def load_set(spec: str) -> list[Design]:
    """Every design of a task set, loaded and verified by tasksets.load_taskset."""
    return designs_of(load_taskset(spec))


def main_outputs(d: Design) -> list:
    wide = [o for o in d.outputs if o[1] > 1]
    return wide or list(d.outputs)


def widths(ports) -> list:
    return sorted(w for _, w in ports)


def compared_outputs(e: Design) -> list:
    """Every eval output that takes more than one value on its own bench. Each of its bits is compared with every
    training output bit, so a shared narrow output (a less-than flag) or a single shared bit of a wider output (a
    parity bit that is bit 0 of a count) is found beside outputs that differ."""
    return [(n, w) for n, w in e.outputs if n in e.varying]


def varying_bits(e: Design) -> set:
    """(eval output, bit) for every bit that takes both values on the eval item's own bench."""
    if e.vbits is not None:
        return set(e.vbits)
    return {(n, b) for n, w in e.outputs if n in e.varying for b in range(w)}


def is_candidate(e: Design, t: Design) -> bool:
    """Same kind and the same input widths up to order; any training output may then hold a shared bit."""
    return e.kind == t.kind and widths(e.inputs) == widths(t.inputs) and bool(t.outputs) and bool(e.varying)


def mappings(groups: list) -> Iterator[dict]:
    """Every width-keeping map, generated lazily: ``groups`` is [(training names, eval names)] per width."""
    if not groups:
        yield {}
        return
    (tnames, enames), rest = groups[0], groups[1:]
    for perm in itertools.permutations(enames):
        head = dict(zip(tnames, perm))
        for tail in mappings(rest):
            yield {**head, **tail}


def bijections(e: Design, t: Design) -> tuple[list[dict], int]:
    """Up to MAX_MAPPINGS maps from the training design's inputs to the eval design's inputs that keep widths, drawn
    from a lazy stream, and how many exist; fewer returned than exist means an incomplete search. Two sequential
    designs that both declare a reset have their resets mapped to each other (the bench matches their polarity)."""
    fixed = {t.reset[0]: e.reset[0]} if e.kind == "seq" and e.reset and t.reset else {}
    by_width = {}
    for n, w in t.inputs:
        if n not in fixed:
            by_width.setdefault(w, []).append(n)
    groups = [(tnames, [n for n, ew in e.inputs if ew == w and n not in fixed.values()])
              for w, tnames in sorted(by_width.items())]
    if any(len(tn) != len(en) for tn, en in groups):
        return [], 0
    total = math.prod(math.factorial(len(enames)) for _, enames in groups)
    return [{**fixed, **m} for m in itertools.islice(mappings(groups), MAX_MAPPINGS)], total


def renamed(src: str, prefix: str) -> tuple[str, dict]:
    """The source with every module it declares renamed to ``prefix``_name; returns (text, old -> new)."""
    names = re.findall(r"^\s*module\s+(?:automatic\s+)?(\w+)", src, re.M)
    table = {n: f"{prefix}_{n}" for n in names}
    for old, new in table.items():
        src = re.sub(rf"\b{old}\b", new, src)
    return src, table


def checks_of(e: Design, cands: list) -> list[tuple]:
    """(mask register, candidate index, mapping index, eval output, eval bit, training output, training width,
    instance tag) per comparison of one eval output bit with every bit of one training output."""
    out = []
    for k, t, maps in cands:
        for m_i in range(len(maps)):
            tag = f"t{k}_{m_i}"
            for en, ew in compared_outputs(e):
                out += [(f"d_{tag}_{en}_{b}_{tn}", k, m_i, en, b, tn, tw, tag)
                        for b in range(ew) for tn, tw in t.outputs]
    return out


def wire_checks(e: Design) -> list[tuple]:
    """(mask register, eval output, eval bit) for comparing every compared eval bit with every input bit."""
    return [(f"w_{en}_{b}", en, b) for en, ew in compared_outputs(e) for b in range(ew)]


def run_tool(cmd: list, cwd: str, timeout: int, what: str) -> str:
    """Run a simulator tool writing to files; its stdout, or RuntimeError unless it exits 0. It is stopped as soon as
    either file passes MAX_OUTPUT_BYTES or the time limit passes, with every process it started: in a new session
    whose group is killed, or, after score.share_process_group(), in this process's group (where a group watchdog sees
    it) and stopped with score.kill_tree."""
    out, err = Path(cwd) / "stdout.txt", Path(cwd) / "stderr.txt"
    own = tool_group["own"]
    with out.open("wb") as fo, err.open("wb") as fe:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=fo, stderr=fe, start_new_session=own)
        deadline, why = time.monotonic() + timeout, None
        try:
            while proc.poll() is None:
                if out.stat().st_size > MAX_OUTPUT_BYTES or err.stat().st_size > MAX_OUTPUT_BYTES:
                    why = f"printed more than {MAX_OUTPUT_BYTES} bytes"
                elif time.monotonic() > deadline:
                    why = f"timed out after {timeout}s"
                if why:
                    break
                time.sleep(POLL_S)
        finally:
            # An overrun or interrupted tool goes with everything it started. Only while it is unreaped does its pid
            # still name its group and tree; once reaped the id may already belong to another process.
            if proc.returncode is None:
                if own:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass
                else:
                    kill_tree(proc.pid)
            proc.wait()
    if not why and max(out.stat().st_size, err.stat().st_size) > MAX_OUTPUT_BYTES:
        why = f"printed more than {MAX_OUTPUT_BYTES} bytes"
    if why:
        raise RuntimeError(f"{what}: {why}")
    if proc.returncode:
        raise RuntimeError(f"{what}: exit {proc.returncode}: {err.read_text(errors='replace')[-800:]}")
    return out.read_text(errors="replace")


def records(stdout: str, expected: dict, what: str) -> dict:
    """{key: (mismatch mask, complement mismatch mask)} from the bench's FD lines (key (candidate, mapping, eval
    output, eval bit, training output)) and FW lines (key (eval output, eval bit)); bit j of the first mask is set when
    the eval bit differed from bit j of the training output (or input bus) on some vector, of the second when it
    differed from that bit's complement. ``expected`` maps each key to its mask width. RuntimeError unless every
    expected key appears exactly once with two binary masks of exactly that width and nothing else starts with FD or
    FW (a short mask would read its missing high bits as equal)."""
    got = {}
    for line in stdout.splitlines():
        if not line.startswith(("FD", "FW")):
            continue
        m = RECORD.fullmatch(line.strip())
        if m and m[1] == "FD":
            key = (int(m[2]), int(m[3]), m[4], int(m[5]), m[6])
        elif m and m[1] == "FW" and m[2] == "-":
            key = (m[4], int(m[5]))
        else:
            key = None
        if key is None or key in got or key not in expected or not len(m[7]) == len(m[8]) == expected[key]:
            raise RuntimeError(f"{what}: malformed, repeated, unexpected or short record {line[:200]!r}")
        got[key] = (int(m[7], 2), int(m[8], 2))
    if len(got) != len(expected):
        raise RuntimeError(f"{what}: {len(expected) - len(got)} of {len(expected)} comparison records missing")
    return got


def bench(e: Design, cands: list[tuple[int, Design, list]]) -> str:
    """One bench driving the eval design and every (candidate, bijection) instance from one input bus. For each
    compared eval bit and training output it keeps a mask of the training bits that ever differed from it (!==, so an
    unknown on one side only is a difference), and one mask against the input bus bits."""
    seq = e.kind == "seq"
    iw = sum(w for _, w in e.inputs)
    sources, lines = [], []
    src, table = renamed(e.ref, "E")
    sources.append(src)
    pos, slices = iw, {}
    for n, w in e.inputs:
        slices[n] = f"in_bus[{pos - 1}:{pos - w}]"
        pos -= w
    conns = ([".clk(clk)"] if seq else []) + [f".{n}({slices[n]})" for n, _ in e.inputs]
    for n, w in e.outputs:
        lines.append(f"  wire [{w - 1}:0] e_{n};")
        conns.append(f".{n}(e_{n})")
    lines.append(f"  {table[e.module]} ue ({', '.join(conns)});")
    for k, t, maps in cands:
        tsrc, ttable = renamed(t.ref, f"T{k}")
        sources.append(tsrc)
        for m_i, m in enumerate(maps):
            tag = f"t{k}_{m_i}"
            # A training reset of the other polarity is driven inverted: designs equal up to reset convention match.
            flip = {t.reset[0]} if seq and t.reset and e.reset and t.reset[1] != e.reset[1] else set()
            conns = ([".clk(clk)"] if seq else []) + [f".{n}({'~' if n in flip else ''}{slices[m[n]]})"
                                                      for n, _ in t.inputs]
            for n, w in t.outputs:
                lines.append(f"  wire [{w - 1}:0] {tag}_{n};")
                conns.append(f".{n}({tag}_{n})")
            lines.append(f"  {ttable[t.module]} u{tag} ({', '.join(conns)});")
    checks, wires = checks_of(e, cands), wire_checks(e)
    used = sorted({tw for *_, tw, _ in checks} | {iw})
    funcs = "".join(
        f"  function [{w - 1}:0] neq{w};\n    input e;\n    input [{w - 1}:0] t;\n    integer j;\n"
        f"    begin\n      for (j = 0; j < {w}; j = j + 1) neq{w}[j] = (e !== t[j]);\n    end\n  endfunction\n"
        f"  function [{w - 1}:0] ncq{w};\n    input e;\n    input [{w - 1}:0] t;\n    integer j;\n"
        f"    begin\n      for (j = 0; j < {w}; j = j + 1) ncq{w}[j] = (e !== ~t[j]);\n    end\n  endfunction\n"
        for w in used)
    lines += [f"  reg [{tw - 1}:0] {reg} = 0, {reg}_c = 0;" for reg, *_, tw, _ in checks]
    lines += [f"  reg [{iw - 1}:0] {reg} = 0, {reg}_c = 0;" for reg, _, _ in wires]
    compare = "".join(f"      {reg} = {reg} | neq{tw}(e_{en}[{b}], {tag}_{tn});\n"
                      f"      {reg}_c = {reg}_c | ncq{tw}(e_{en}[{b}], {tag}_{tn});\n"
                      for reg, _, _, en, b, tn, tw, tag in checks)
    compare += "".join(f"      {reg} = {reg} | neq{iw}(e_{en}[{b}], in_bus);\n"
                       f"      {reg}_c = {reg}_c | ncq{iw}(e_{en}[{b}], in_bus);\n" for reg, en, b in wires)
    report = "".join(f'    $display("FD {k} {m_i} {en} {b} {tn} %b %b", {reg}, {reg}_c);\n'
                     for reg, k, m_i, en, b, tn, _, _ in checks)
    report += "".join(f'    $display("FW - - {en} {b} - %b %b", {reg}, {reg}_c);\n' for reg, en, b in wires)
    own = len(e.stimulus)
    if seq:
        body = (f"    in_bus = 0;\n    @(negedge clk);\n    for (v = 0; v < {own}; v = v + 1) begin\n"
                f"      in_bus = stim[v];\n      @(negedge clk);\n{compare}    end\n")
    else:
        extra = 1 << iw if iw <= EXHAUSTIVE_BITS else COMB_RANDOM
        nxt = "in_bus = v;" if iw <= EXHAUSTIVE_BITS else (
            "in_bus = {" + ", ".join(["$random(seed)"] * ((iw + 31) // 32)) + "};")
        body = (f"    for (v = 0; v < {own}; v = v + 1) begin\n      in_bus = stim[v];\n      #1;\n{compare}    end\n"
                f"    for (v = 0; v < {extra}; v = v + 1) begin\n      {nxt}\n      #1;\n{compare}    end\n")
    clock = "  reg clk = 1'b0;\n  always #5 clk = ~clk;\n" if seq else ""
    return (
        "\n".join(sources)
        + f"\n`timescale 1ns/1ps\nmodule fd_tb;\n{clock}  reg [{iw - 1}:0] in_bus;\n  integer v;\n"
        + "  integer seed = 12345;\n"
        + f"  reg [{iw - 1}:0] stim [0:{max(len(e.stimulus), 1) - 1}];\n"
        + "  initial $readmemh(\"stim.hex\", stim);\n"
        + funcs
        + "\n".join(lines)
        + f"\n  initial begin\n{body}{report}    $finish;\n  end\nendmodule\n"
    )


def expected_keys(e: Design, cands: list) -> dict:
    """Every record the bench prints, with its mask width (training output width, or the input bus width)."""
    iw = sum(w for _, w in e.inputs)
    return ({(k, m_i, en, b, tn): tw for _, k, m_i, en, b, tn, tw, _ in checks_of(e, cands)}
            | {(en, b): iw for _, en, b in wire_checks(e)})


def simulate(e: Design, cands: list) -> dict:
    """One Icarus run of ``cands`` against ``e``: the mismatch mask of every comparison (see records)."""
    expected = expected_keys(e, cands)
    with tempfile.TemporaryDirectory(prefix="fd-", dir=worker_state["scratch"]) as tmp:
        (Path(tmp) / "fd.v").write_text(bench(e, cands))
        (Path(tmp) / "stim.hex").write_text("".join(f"{w:x}\n" for w in e.stimulus))
        run_tool([*simulator()["iverilog"], "-g2012", "-s", "fd_tb", "-o", "fd.vvp", "fd.v"], tmp, COMPILE_TIMEOUT_S,
                 f"{e.name}: compiling the bench")
        out = run_tool([*simulator()["vvp"], "-n", "fd.vvp"], tmp, RUN_TIMEOUT_S, f"{e.name}: simulating the bench")
    return records(out, expected, e.name)


def bench_cost(e: Design, cand: tuple) -> int:
    """Mask registers one candidate adds to a bench."""
    _, t, maps = cand
    return 2 * len(maps) * sum(w for _, w in compared_outputs(e)) * len(t.outputs)


def batches(e: Design, cands: list) -> Iterator[list]:
    """The candidates in groups of at most MAX_INSTANCES training instances (one per mapping) and MAX_MASKS mask
    registers per bench."""
    group, size, cost = [], 0, 0
    for c in cands:
        if group and (size + len(c[2]) > MAX_INSTANCES or cost + bench_cost(e, c) > MAX_MASKS):
            yield group
            group, size, cost = [], 0, 0
        group.append(c)
        size += len(c[2])
        cost += bench_cost(e, c)
    if group:
        yield group


def verdict(e: Design, t: Design, k: int, maps: list, masks: dict, trivial: set) -> dict | None:
    """The match of training candidate ``t`` (index ``k``), or None. A complement counts as a match of the same kind
    and carries a "~". "outputs": eval output -> the equal-width training outputs equal to it bit for bit in order
    ("tout"), or equal to its complement ("~tout"); "bits": "out[b]" -> the training bits "tout[j]" (or "~tout[j]")
    equal to that varying, non-trivial eval bit on every vector. Full: under one input mapping every varying main eval
    output equals a training output or its complement. full_reverse: under one mapping every varying main training
    output equals an eval output (the eval design supplies the training design's whole answer). The top-level inputs,
    outputs and bits are the best mapping's;
    "mappings" lists every mapping with any hit, so a hit under one mapping is never hidden by another."""
    compared = compared_outputs(e)
    live = varying_bits(e) - trivial
    mains = [n for n, _ in main_outputs(e) if n in e.varying]
    tmains = [n for n, _ in main_outputs(t) if n in t.varying]
    tw = dict(t.outputs)
    best, hits = None, []
    for m_i, m in enumerate(maps):
        ports = {}
        for en, ew in compared:
            if all((en, b) not in live for b in range(ew)):
                continue  # every varying bit of this port is a wire under the wire rule: the port is not compared
            eq = [f"{sign}{tn}" for tn, w in t.outputs if w == ew for pol, sign in ((0, ""), (1, "~"))
                  if all(not masks[(k, m_i, en, b, tn)][pol] >> b & 1 for b in range(ew))]
            if eq:
                ports[en] = eq
        bits = {}
        for en, ew in compared:
            for b in range(ew):
                if (en, b) not in live:
                    continue
                hit = [f"{sign}{tn}[{j}]" for tn, _ in t.outputs for j in range(tw[tn])
                       for pol, sign in ((0, ""), (1, "~")) if not masks[(k, m_i, en, b, tn)][pol] >> j & 1]
                if hit:
                    bits[f"{en}[{b}]"] = hit
        if not (bits or ports):
            continue
        full = bool(mains) and all(n in ports for n in mains)
        tmatched = {tp.lstrip("~") for tps in ports.values() for tp in tps}
        reverse = bool(tmains) and all(n in tmatched for n in tmains)
        hits.append({"inputs": dict(m), "outputs": ports, "bits": bits, "full": full, "full_reverse": reverse})
        score = (full, len(bits), len(ports))
        if best is None or score > best[0]:
            best = (score, hits[-1])
    if best is None:
        return None
    top = best[1]
    return {"eval": e.name, "train": t.name, "full": top["full"], "full_reverse": any(h["full_reverse"] for h in hits),
            "inputs": top["inputs"], "outputs": top["outputs"], "bits": top["bits"], "mappings": hits}


def union_bits(match: dict) -> dict:
    """Every shared bit of a match under any of its input mappings: "out[b]" -> sorted training bits."""
    out = {}
    for m in match["mappings"]:
        for hbit, tbits in m["bits"].items():
            out.setdefault(hbit, set()).update(tbits)
        for en, tports in m["outputs"].items():
            out.setdefault(f"{en}[*]", set()).update(tports)
    return {k: sorted(v) for k, v in sorted(out.items())}


def compare_one(job):
    """(eval design, [(index, training design)]) -> (eval name, match records, indices of the training designs
    simulated against it, incomplete searches, eval bits skipped under the wire rule). Only when the wire rule applies
    (run_layers' skip_wires) and the copy is proved (wire_proved) is an eval bit equal to one input bit or its inverse
    skipped; a bit that depends on two or more inputs, or whose copy is not proved, is always compared."""
    e, train = job
    cands, incomplete = [], []
    for k, t in train:
        if is_candidate(e, t):
            maps, total = bijections(e, t)
            if not maps:
                continue
            cands.append((k, t, maps))
            if total > len(maps):
                incomplete.append({"eval": e.name, "train": t.name, "mappings": total, "tried": len(maps)})
    if not cands:
        return e.name, [], [], incomplete, []
    every = (1 << sum(w for _, w in e.inputs)) - 1
    found, trivial = [], None
    # Each bench holds whole candidates, so its masks are turned into verdicts and dropped before the next bench runs:
    # at most one bench's masks (MAX_MASKS registers) are held at a time.
    for group in batches(e, cands):
        masks = simulate(e, group)
        if trivial is None:
            trivial = wire_bits(e, masks, every) if worker_state["skip_wires"] and wire_proved(e) else set()
        found += [m for k, t, maps in group if (m := verdict(e, t, k, maps, masks, trivial))]
    return e.name, found, [k for k, _, _ in cands], incomplete, sorted(f"{en}[{b}]" for en, b in trivial)


def wire_proved(e: Design) -> bool:
    """Whether the bench proves a copy: only a combinational design whose inputs total EXHAUSTIVE_BITS or fewer is
    driven with every input word, so only there does "equal on every vector" mean equal on every input. A sequential
    design is proved over its reachable states by the machine layer (vgen.machines.wire_bits), never here."""
    return e.kind == "comb" and sum(w for _, w in e.inputs) <= EXHAUSTIVE_BITS


def wire_bits(e: Design, masks: dict, every: int) -> set:
    """The wire rule: (output, bit) for every varying compared eval bit equal to one input bit, or to its inverse, on
    every vector of the bench (its input-bus mask has a clear bit). A bit that depends on two or more inputs never
    qualifies."""
    return {(en, b) for en, ew in compared_outputs(e) for b in range(ew)
            if (en, b) in varying_bits(e) and (~masks[(en, b)][0] & every or ~masks[(en, b)][1] & every)}


def pool_map(pool: ProcessPoolExecutor, fn, jobs: list) -> Iterator:
    """fn over jobs in the pool, yielded in order with at most POOL_WINDOW jobs submitted and unread, so finished
    results never pile up behind a slow one; RuntimeError when a worker dies, so a lost result is never read as no
    match."""
    pending = collections.deque()
    try:
        for job in jobs:
            pending.append(pool.submit(fn, job))
            if len(pending) >= POOL_WINDOW:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()
    except BrokenProcessPool as e:
        raise RuntimeError(f"a dedupe worker died before returning its result ({e}); no verdict") from e
    finally:
        for f in pending:
            f.cancel()


def operation_layer(evals: list[Design], train: list[Design]) -> list[dict]:
    """Every eval design whose operation a training design computes."""
    by_op = {}
    for t in train:
        by_op.setdefault(t.operation, []).append(t.name)
    return [{"eval": e.name, "operation": e.operation, "train": by_op[e.operation]} for e in evals if e.operation in by_op]


def width_hook(family: str):
    """(parameter, widths) for a family that declares COMMON_WIDTH, else None."""
    return getattr(FAMILIES[family], "COMMON_WIDTH", None) if family in FAMILIES else None


def hooked(d: Design) -> bool:
    """A generated item of a family that declares COMMON_WIDTH (a hand task is never rebuilt)."""
    return bool(d.params) and width_hook(d.family) is not None


def common_widths(fe: str, ft: str) -> list[int]:
    """The smallest and largest widths both families build that are not powers of two; [] when none is shared."""
    he, ht = width_hook(fe), width_hook(ft)
    if he is None or ht is None:
        return []
    shared = sorted(w for w in set(he[1]) & set(ht[1]) if w & (w - 1))
    return sorted({shared[0], shared[-1]}) if shared else []


def variant(d: Design) -> tuple[str, str]:
    """(family, parameters without the width parameter): the circuit apart from its size."""
    params = json.loads(d.params)
    params.pop(width_hook(d.family)[0])
    return d.family, json.dumps(params, sort_keys=True)


@functools.lru_cache(maxsize=512)
def rebuilt(family: str, rest: str, width: int) -> Design:
    """The family's reference and bench at ``width``, every other parameter as in ``rest``; built once per process."""
    params = {**json.loads(rest), width_hook(family)[0]: width}
    item = build_item(FAMILIES[family], params, item_rng("common-width", width, 0, "surface"),
                      item_rng("common-width", width, 0, "stimulus"))
    return design_from_item(item, f"{family}:{rest}")


def common_width_one(job):
    """(width, [eval variants], [training variants]) -> [(eval variant, width, {training variant: (verdict, shared
    bits)})], incomplete searches. Each variant is built once at this width; the verdict is "full", "partial", "none",
    or "not compared" when the two interfaces are not candidates at this width; the shared bits are compare_one's."""
    width, evars, tvars = job
    train = [(k, rebuilt(ft, trest, width)) for k, (ft, trest) in enumerate(tvars)]
    out, incomplete, skipped = [], [], {}
    for fe, rest in evars:
        e = rebuilt(fe, rest, width)
        _, found, compared, inc, wires = compare_one((e, train))
        if wires:
            skipped[f"{fe}:{rest}@{width}"] = wires
        compared = {f"{tvars[k][0]}:{tvars[k][1]}" for k in compared}
        incomplete += inc
        got = {m["train"]: ("full" if m["full"] else "partial", union_bits(m)) for m in found}
        out.append(((fe, rest), width, {f"{ft}:{trest}": got.get(f"{ft}:{trest}", (
            "none" if f"{ft}:{trest}" in compared else "not compared", {})) for ft, trest in tvars}))
    return out, incomplete, skipped


def common_width_layer(evals: list[Design], train: list[Design], pool) -> tuple[list[dict], list, set, dict]:
    """Matches at shared widths, item by item, incomplete searches, and the (eval, training) design name pairs that
    were simulated at some shared width."""
    tvars = {}
    for t in train:
        if hooked(t):
            tvars.setdefault(variant(t), []).append(t)
    wanted, evars = {}, {}  # (eval variant, training variant) -> widths
    for e in evals:
        if not hooked(e):
            continue
        ev = variant(e)
        evars.setdefault(ev, []).append(e)
        for tv, members in tvars.items():
            if members[0].kind == e.kind:
                wanted[(ev, tv)] = common_widths(e.family, tv[0])
    by_width = {}
    for (ev, tv), ws in wanted.items():
        for w in ws:
            group = by_width.setdefault(w, (set(), set()))
            group[0].add(ev)
            group[1].add(tv)
    jobs = [(w, sorted(evs), sorted(tvs)) for w, (evs, tvs) in sorted(by_width.items())]
    verdict, incomplete = {}, []  # (eval variant, training variant name) -> verdicts at its widths
    skipped = {}
    for rows, inc, wires in pool_map(pool, common_width_one, jobs):
        incomplete += inc
        skipped.update(wires)
        for ev, w, got in rows:
            for tv_name, v in got.items():
                ft, trest = tv_name.split(":", 1)
                if w in wanted.get((ev, (ft, trest)), ()):
                    verdict.setdefault((ev, tv_name), {})[w] = v
    matches, compared = [], set()
    for (ev, tv_name), by_w in sorted(verdict.items()):
        ft, trest = tv_name.split(":", 1)
        by_w = {w: v for w, v in by_w.items() if v[0] != "not compared"}
        if by_w:
            compared |= {(e.name, t.name) for e in evars[ev] for t in tvars[(ft, trest)]}
        if all(v == "none" for v, _ in by_w.values()):
            continue
        full = all(v == "full" for v, _ in by_w.values())
        for e in evars[ev]:
            matches.append({"eval": e.name, "train": [t.name for t in tvars[(ft, trest)]], "full": full,
                            "eval_variant": f"{ev[0]}:{ev[1]}", "train_variant": tv_name,
                            "widths": {str(w): v for w, (v, _) in sorted(by_w.items())},
                            "bits_by_width": {str(w): bits for w, (_, bits) in sorted(by_w.items()) if bits}})
    records = []
    for key, bits in sorted(skipped.items()):
        name, width = key.rsplit("@", 1)
        fe, rest = name.split(":", 1)
        against = sorted({set_of(t.name) for (ev, tv_name), by_w in verdict.items() if ev == (fe, rest)
                          and by_w.get(int(width), ("not compared",))[0] != "not compared"
                          for t in tvars[tuple(tv_name.split(":", 1))]})
        records += [{"eval": e.name, "layer": "common_width", "bits": [f"{b}@{width}" for b in bits],
                     "against_sets": against} for e in evars[(fe, rest)] if against]
    return matches, incomplete, compared, records


def fsm_layer(evals: list[Design], train: list[Design], skip_wires: bool = False) -> tuple[list[dict], list[dict], set, dict]:
    """Machines whose minimal reachable tables match (full) or share one output bit's machine (partial), compared by
    signatures over the inputs each machine reads (vgen.machines projects unused inputs away), whatever the declared
    input counts. A signature is computed only when a machine on the other side has one over the same projected input
    count, so only those can make a search incomplete. Under the wire rule a bit proved to be a registered copy of one
    input bit (or its inverse) over every reachable state gets no per-bit signature. Returns matches, incomplete
    searches, the (eval, training) pairs compared, and the skipped wire bits ([{eval, layer, bits, against_sets}])."""
    tables = [d for d in evals + train if d.table]
    proj = {d.name: machines.signature_inputs(d.table[0], d.table[2], d.table[3]) for d in tables}
    wires = {d.name: machines.wire_bits(d.table[0], d.table[2], d.table[3]) if skip_wires else set() for d in tables}

    def counts(side):
        whole = {proj[d.name][0] for d in side if d.table}
        bits = {k for d in side if d.table for b, k in proj[d.name][1].items() if b not in wires[d.name]}
        return whole, bits
    ewhole, ebits = counts(evals)
    twhole, tbits = counts(train)
    sigs, incomplete = {}, []
    for d, (whole_ok, bits_ok) in [(d, (twhole, tbits)) for d in evals if d.table] + \
            [(d, (ewhole, ebits)) for d in train if d.table]:
        if d.name in sigs:
            continue
        nin, _, nxt, out = d.table
        sigs[d.name] = machines.machine_signatures(nin, nxt, out, whole_ok, bits_ok, wires[d.name])
        used = ({proj[d.name][0]} & whole_ok) | ({k for b, k in proj[d.name][1].items()} & bits_ok)
        if any(not machines.orders_complete(k) for k in used):
            incomplete.append({"design": d.name, "input_bits": max(used), "orders_tried": machines.MAX_INPUT_ORDERS})
    matches, compared, skipped = [], set(), []
    tsets = sorted({set_of(t.name) for t in train if t.table})
    for e in evals:
        if not e.table:
            continue
        whole, bits = sigs[e.name]
        if wires[e.name] and tsets:
            skipped.append({"eval": e.name, "layer": "fsm", "bits": sorted(f"out[{b}]" for b in wires[e.name]),
                            "against_sets": tsets})
        for t in train:
            if not t.table:
                continue
            compared.add((e.name, t.name))
            twh, tb = sigs[t.name]
            shared = len(bits & tb)
            same = whole is not None and whole == twh
            if same or shared:
                matches.append({"eval": e.name, "train": t.name, "full": same, "shared_bits": shared})
    return matches, incomplete, compared, skipped


def coverage(evals: list[Design], train: list[Design], compared: set) -> dict:
    """How every (eval, training) design pair is decided, counted per family pair. "compared": some behavioural layer
    simulated or tabulated the pair. "decided_by_kind": one is combinational and the other sequential, so they cannot
    compute the same function. "decided_by_operation": no layer compared them (their interfaces never became
    candidates) and their operations (operations.json) differ, the recorded rule that keeps them apart. "undecided":
    no layer compared them and nothing records them as different operations."""
    out = {"compared": {}, "decided_by_kind": {}, "decided_by_operation": {}, "undecided": {}}
    for e in evals:
        for t in train:
            if (e.name, t.name) in compared:
                key, row = "compared", (e.family, t.family)
            elif e.kind != t.kind:
                key, row = "decided_by_kind", (e.family, t.family)
            elif e.operation and t.operation and e.operation != t.operation:
                key, row = "decided_by_operation", (e.family, t.family, e.operation, t.operation)
            else:
                key, row = "undecided", (e.family, t.family, e.operation, t.operation)
            out[key][row] = out[key].get(row, 0) + 1
    return {key: [[*row, n] for row, n in sorted(rows.items())] for key, rows in out.items()}


def compare_with_training(e: Design):
    """compare_one against the training designs this worker inherited (see run_layers)."""
    return compare_one((e, worker_state["train"]))


def set_of(name: str) -> str:
    """The set part of a design name "set/id"."""
    return name.rsplit("/", 1)[0]


def same_shape_layer(evals: list[Design], pool) -> tuple[list[dict], set, list, list]:
    """Matches, compared (eval, training) name pairs, incomplete searches and the bits the wire rule skipped
    ([{eval, layer, bits, against_sets: training sets compared}]), folded as each result arrives."""
    names = [t.name for _, t in worker_state["train"]]
    matches, pairs, incomplete, skipped = [], set(), [], []
    for name, found, compared, inc, wires in pool_map(pool, compare_with_training, evals):
        matches += found
        pairs |= {(name, names[k]) for k in compared}
        incomplete += inc
        if wires:
            skipped.append({"eval": name, "layer": "same_shape", "bits": wires,
                            "against_sets": sorted({set_of(names[k]) for k in compared})})
    return matches, pairs, incomplete, skipped


def run_layers(evals: list[Design], train: list[Design], workers: int, layers: tuple = None,
               skip_wires: bool = False) -> dict:
    """Every layer in ``layers`` (default all of BEHAVIOURAL) plus the operation layer and the coverage of every
    pair; a layer not run is reported as an empty list. ``skip_wires`` applies the wire rule in every layer, to
    proved wire bits only (wire_proved, machines.wire_bits); every skipped bit is listed under "wire_bits_skipped"
    with its eval design, layer and the training sets it was compared against. Without it every bit is compared."""
    layers = BEHAVIOURAL if layers is None else layers
    require_simulator()
    same, width, fsm, inc_same, inc_width, inc_fsm, skipped, skipped_cw, skipped_fsm = [], [], [], [], [], [], [], [], []
    compared, same_pairs = set(), 0
    # Forked workers inherit the indexed training designs here, so a job carries one eval design, not the list.
    worker_state["train"] = list(enumerate(train))
    worker_state["skip_wires"] = skip_wires
    # Every bench of the run is compiled under one scratch folder, removed however the run ends (an exception, Ctrl-C,
    # or SIGTERM turned into SystemExit by stop_on_sigterm).
    clear_stale_scratch()
    worker_state["scratch"] = tempfile.mkdtemp(prefix=f"fd-run-{os.getpid()}-")
    try:
        with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("fork")) as pool:
            if "same_shape" in layers:
                same, pairs, inc_same, skipped = same_shape_layer(evals, pool)
                compared |= pairs
                same_pairs = len(pairs)
            if "common_width" in layers:
                width, inc_width, pairs, skipped_cw = common_width_layer(evals, train, pool)
                compared |= pairs
    finally:
        shutil.rmtree(worker_state["scratch"], ignore_errors=True)
        worker_state["scratch"] = None
    if "fsm" in layers:
        fsm, inc_fsm, pairs, skipped_fsm = fsm_layer(evals, train, skip_wires)
        compared |= pairs
    return {"operation": operation_layer(evals, train), "same_shape": same,
            "same_shape_pairs": same_pairs, "common_width": width, "fsm": fsm,
            "coverage": coverage(evals, train, compared), "incomplete_searches": inc_same + inc_width + inc_fsm,
            "layers_run": list(layers), "wire_rule_applied": skip_wires,
            "wire_bits_skipped": skipped + skipped_cw + skipped_fsm}


def clear_stale_scratch() -> None:
    """Remove run scratch folders (fd-run-<pid>-...) whose process is gone: a run killed outright (SIGKILL) cannot
    clean up after itself, so the next run does."""
    for d in Path(tempfile.gettempdir()).glob("fd-run-*-*"):
        pid = d.name.split("-")[2]
        if pid.isdigit() and not pid_alive(int(pid)):
            shutil.rmtree(d, ignore_errors=True)


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_on_sigterm() -> None:
    """Turn SIGTERM into SystemExit in this process, so cleanup (run_layers' scratch folder) runs on a polite kill."""
    def stop(signum, frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, stop)


def flagged(layers: dict) -> dict[str, set]:
    """Eval design names caught by each layer (full matches), and under "partial" those sharing only some output's
    function in any behavioural layer."""
    out = {"operation": {m["eval"] for m in layers["operation"]}}
    out.update({layer: {m["eval"] for m in layers[layer] if m["full"]} for layer in BEHAVIOURAL})
    out["partial"] = {m["eval"] for layer in BEHAVIOURAL for m in layers[layer] if not m["full"]} - set().union(
        *(out[layer] for layer in BEHAVIOURAL))
    return out


def prienc_training_designs() -> list[Design]:
    """Every distinct priority encoder the training region draws, built in memory."""
    rng, seen = item_rng("known-leak", 0, 0, "params"), {}
    for _ in range(KNOWN_LEAK_DRAWS):
        params = draw_params(FAMILIES["prienc"], rng, "train")
        seen.setdefault(json.dumps(params, sort_keys=True), params)
    return [design_from_item(build_item(FAMILIES["prienc"], p, item_rng("known-leak", 0, 0, "surface"),
                                        item_rng("known-leak", 0, 0, "stimulus")), f"prienc/{identity('prienc', p)}")
            for _, p in sorted(seen.items())]


def known_leaks(manifest: Path, workers: int) -> dict:
    """The 17 pinned leaks of the retired official set, rebuilt, against every training-region priority encoder;
    "missed" lists each that neither same_shape nor common_width catches in full (the operation tag alone does not
    count: it catches every zerocount row by construction)."""
    _, rows = read_rows(manifest)
    leaks = [r for r in rows if r["id"] in KNOWN_LEAKS]
    absent = sorted(set(KNOWN_LEAKS) - {r["id"] for r in leaks})
    if absent:
        raise SystemExit(f"{manifest}: the pinned leaks {absent} are not listed")
    train = prienc_training_designs()
    evals = [design_from_item(build_item(FAMILIES[r["family"]], r["params"], item_rng("known-leak", 0, 0, "surface"),
                                         item_rng("known-leak", 0, 0, "stimulus")), f"retired/{r['id']}")
             for r in leaks]
    layers = run_layers(evals, train, workers)
    caught = flagged(layers)
    table = []
    for e, r in zip(evals, leaks):
        hit = {layer: e.name in names for layer, names in caught.items()}
        table.append({"id": r["id"], "mode": r["params"]["mode"], "n": r["params"]["n"], **hit,
                      "behavioural": hit["same_shape"] or hit["common_width"]})
    return {
        "manifest": str(manifest),
        "train_items": [t.name for t in train],
        "items": table,
        "caught": {layer: sum(row[layer] for row in table) for layer in ("operation", "same_shape", "common_width",
                                                                          "behavioural")},
        "missed": [row["id"] for row in table if not row["behavioural"]],
        "total": len(table),
        "layers": layers,
    }


def drop_items(eval_specs: list[str], gone_by_name: dict, min_kept: int, confirm_official: bool,
               roles: frozenset = DROPPABLE_ROLES) -> None:
    """Remove the named items from their generated eval, dev or val folders. Every folder is checked first (role, a
    real directory, the survivor count), every one is rebuilt in a staged copy verified by load_taskset, and only
    then are they changed in place behind one transaction journal. SystemExit before any folder changes if a check
    fails."""
    plans = []
    for spec in eval_specs:
        if spec in HAND:
            raise SystemExit(f"{spec}: a hand-written set is never edited by --drop")
        if DROP_JOURNAL.exists():
            raise SystemExit(f"a previous --drop did not finish ({DROP_JOURNAL} exists); run --finish-drop first")
        taskset, folder = load_taskset(spec), resolve_dir(spec)
        if taskset.role not in roles:
            raise SystemExit(f"{spec}: role {taskset.role}; --drop edits only {sorted(roles)} sets")
        if Path(spec).is_symlink() or any((folder / t).is_symlink() for t in taskset.ids):
            raise SystemExit(f"{spec}: a symlinked folder or item; --drop edits only real directories")
        gone = {n.rsplit("/", 1)[1]: why for n, why in gone_by_name.items() if n.rsplit("/", 1)[0] == taskset.name}
        if not gone:
            continue
        if taskset.role == "eval" and not confirm_official:
            raise SystemExit(f"{spec}: {len(gone)} official items match on a finite trace; confirm each match, then "
                             "pass --confirm-official to delete them")
        kept = len(taskset.tasks) - len(gone)
        if kept < min_kept:
            raise SystemExit(f"{spec}: dropping {len(gone)} would keep {kept} items, below --min-kept {min_kept}")
        plans.append((taskset, folder, gone, kept))
    unmatched = set(gone_by_name) - {f"{ts.name}/{i}" for ts, _, gone, _ in plans for i in gone}
    if unmatched:
        raise SystemExit(f"{sorted(unmatched)[:5]}: flagged items of no given eval set")
    for spec in eval_specs:
        folder = resolve_dir(spec)
        staging = folder.parent / f".{folder.name}.staging"
        if staging.exists():
            # No journal exists (checked above), so no set was changed: the copy is a stale stage, whatever killed it.
            shutil.rmtree(staging)
            print(f"{staging}: removed a stage an interrupted --drop left before changing any set", file=sys.stderr)
    entries = []
    for taskset, folder, gone, kept in plans:
        staging = folder.parent / f".{folder.name}.staging"
        shutil.copytree(folder, staging)
        lines = [json.loads(line) for line in (staging / "manifest.jsonl").read_text().splitlines() if line.strip()]
        header, rows = lines[0], lines[1:]
        header["kept"] = kept
        header["functional_duplicates_dropped"] = header.get("functional_duplicates_dropped", 0) + len(gone)
        (staging / "manifest.jsonl").write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in [header] + [r for r in rows if r["id"] not in gone]))
        with (staging / "rejected.jsonl").open("a") as f:
            for r in rows:
                if r["id"] in gone:
                    f.write(json.dumps({**r, "rejected": gone[r["id"]]}, sort_keys=True) + "\n")
                    shutil.rmtree(staging / r["id"])
        check = load_taskset(str(staging))
        if check.role != taskset.role or len(check.tasks) != kept:
            raise SystemExit(f"{staging}: the staged copy does not verify ({check.role}, {len(check.tasks)} items); "
                             "no set was changed")
        entries.append({"folder": str(folder), "gone": sorted(gone), "kept": kept,
                        "manifest": (staging / "manifest.jsonl").read_text(),
                        "rejected": (staging / "rejected.jsonl").read_text()})
        shutil.rmtree(staging)
    if not entries:
        return
    # Every set is staged and verified. One transaction journal names them all and is written atomically before any
    # set changes: it is either absent (nothing changed) or complete, and --finish-drop completes every set in it.
    atomic_write(DROP_JOURNAL, json.dumps({"sets": entries, "count": len(entries), "sha256": entries_sha256(entries)},
                                          sort_keys=True))
    finish_transaction(DROP_JOURNAL)


def entries_sha256(entries: list) -> str:
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def finish_transaction(journal: Path) -> None:
    """Carry out every set of a complete drop journal; safe to repeat after an interruption. SystemExit, changing
    nothing, when the journal is not complete (its count and checksum disagree with its entries). For each set the
    manifest and rejected.jsonl are replaced atomically first, then the dropped item folders are removed, so the
    folder never goes missing: until it finishes, the set refuses to load (it holds unlisted items)."""
    try:
        plan = json.loads(journal.read_text())
        entries = plan["sets"]
        complete = plan["count"] == len(entries) and plan["sha256"] == entries_sha256(entries)
    except (ValueError, KeyError, TypeError):
        complete = False
    if not complete:
        raise SystemExit(f"{journal}: not a complete drop journal; nothing was finished, inspect it")
    for e in entries:
        folder = Path(e["folder"])
        atomic_write(folder / "rejected.jsonl", e["rejected"])
        atomic_write(folder / "manifest.jsonl", e["manifest"])
        for item_id in e["gone"]:
            if (folder / item_id).exists():
                shutil.rmtree(folder / item_id)
        check = load_taskset(str(folder))
        if len(check.tasks) != e["kept"]:
            raise SystemExit(f"{folder}: holds {len(check.tasks)} items after the drop, the journal says {e['kept']}")
        print(f"{folder}: dropped {len(e['gone'])} functional duplicates, {e['kept']} kept", file=sys.stderr)
    journal.unlink()


def load_side(specs: list[str], roles: frozenset, side: str) -> list[Design]:
    """Every design of the sets given for one CLI side; SystemExit when a set's role belongs on the other side."""
    out = []
    for spec in specs:
        taskset = load_taskset(spec)
        if taskset.role not in roles:
            raise SystemExit(f"{spec}: role {taskset.role} cannot be given as --{side} (takes {sorted(roles)})")
        out += designs_of(taskset)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", action="append", default=[], help="a training set: hand-train or a folder")
    ap.add_argument("--eval", action="append", default=[], help="an evaluation set folder (repeatable)")
    ap.add_argument("--known-leaks", type=Path, help="a retired manifest: report the layers that catch its leaks")
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--drop", action="store_true", help="remove fully matched items from their eval folders")
    ap.add_argument("--min-kept", type=int, help="with --drop: the fewest items each edited set may keep")
    ap.add_argument("--confirm-official", action="store_true",
                    help="with --drop: allow removing items from an official (role eval) set")
    ap.add_argument("--skip-wire-bits", action="store_true",
                    help="apply the wire rule (isolation_sets.json wire_bits): skip, and report, an eval bit equal to "
                         "one input bit or its inverse on every vector")
    ap.add_argument("--finish-drop", action="store_true",
                    help="finish every set of an interrupted --drop's journal, then exit")
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="default: CPUs minus one, at most 4")
    args = ap.parse_args()
    share_process_group()
    stop_on_sigterm()
    if args.known_leaks:
        out = known_leaks(args.known_leaks, args.workers)
        args.report.write_text(json.dumps(out, indent=2) + "\n")
        print(json.dumps({"total": out["total"], "caught": out["caught"], "missed": out["missed"]}))
        sys.exit(1 if out["missed"] else 0)
    if args.finish_drop:
        if not DROP_JOURNAL.exists():
            sys.exit(f"no unfinished --drop ({DROP_JOURNAL} does not exist)")
        finish_transaction(DROP_JOURNAL)
        sys.exit(0)
    if not args.eval or not args.train:
        raise SystemExit("give --train and --eval (each repeatable), or --known-leaks")
    if args.drop and args.min_kept is None:
        raise SystemExit("--drop needs --min-kept")
    train = load_side(args.train, TRAIN_ROLES, "train")
    evals = load_side(args.eval, EVAL_ROLES, "eval")
    if not train or not evals:
        raise SystemExit("every set must hold at least one item")
    layers = run_layers(evals, train, args.workers, skip_wires=args.skip_wire_bits)
    caught = flagged(layers)
    summary = {
        "train_designs": len(train),
        "eval_designs": len(evals),
        "same_shape_pairs_simulated": layers["same_shape_pairs"],
        "operation_matches": len(caught["operation"]),
        "same_shape_full": len(caught["same_shape"]),
        "same_shape_partial": sum(not m["full"] for m in layers["same_shape"]),
        "common_width_full": len(caught["common_width"]),
        "common_width_partial": len({m["eval"] for m in layers["common_width"] if not m["full"]}),
        "common_width_variant_pairs": len({(m["eval_variant"], m["train_variant"]) for m in layers["common_width"]}),
        "fsm_full": len(caught["fsm"]),
        "partial_only": len(caught["partial"]),
        "undecided_family_pairs": len(layers["coverage"]["undecided"]),
        "decided_by_operation_family_pairs": len(layers["coverage"]["decided_by_operation"]),
        "incomplete_searches": len(layers["incomplete_searches"]),
        "eval_items_flagged": len(set().union(*caught.values())),
        "train_sets": args.train,
        "eval_sets": args.eval,
    }
    args.report.write_text(json.dumps({"summary": summary, **layers}, indent=2) + "\n")
    print(json.dumps(summary))
    unsettled = summary["incomplete_searches"] or summary["undecided_family_pairs"]
    if not summary["eval_items_flagged"]:
        sys.exit(1 if unsettled else 0)
    if args.drop:
        gone = {}
        for layer, names in caught.items():
            for name in names if layer != "partial" else ():
                gone.setdefault(name, f"functional duplicate of training data ({layer} layer)")
        drop_items(args.eval, gone, args.min_kept, args.confirm_official)
        if not caught["partial"] and not unsettled:
            return
    sys.exit(1)


if __name__ == "__main__":
    main()
